"""Journal et indicateurs locaux. L'appelant gère les transactions SQLite."""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import stat
from bisect import bisect_right
from datetime import datetime, timezone
from pathlib import Path

ACTIONS = {"remise", "rapport", "state", "analyse", "check", "approve", "begin", "submitted", "confirm", "reconcile",
           "review", "reserve", "decision"}
MOTIFS = {"analyse", "sources", "personne", "relecture", "reservation", "domaine",
          "doublon", "controle", "preuve", "etat", "validation", "mode", "format",
          "prevol", "autre"}
STATUTS = {"brouillon", "bloqué", "validé", "indéterminé", "non confirmé",
           "confirmé", "absence vérifiée", "désaccord"}


def _now():
    return datetime.now(timezone.utc).isoformat()


def _pid(pid, *, ouvrage=False):
    if not ouvrage and isinstance(pid, str) and not re.fullmatch("[0-9]{5,12}", pid):
        raise ValueError("Identifiant de dossier invalide.")
    if not isinstance(pid, str) or not re.fullmatch(r"(?=.{1,80}$)[A-Za-z0-9]{1,32}(?:-[A-Za-z0-9]{1,32})*", pid):
        raise ValueError("Identifiant de dossier invalide.")


def init(db):
    # Éviter executescript, qui peut valider la transaction de l'appelant.
    db.execute("""CREATE TABLE IF NOT EXISTS mesure_tokens(
        seq INTEGER PRIMARY KEY, pid TEXT NOT NULL, cle TEXT NOT NULL UNIQUE,
        entree INTEGER, cache INTEGER, sortie INTEGER, instant TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS mesure_blocages(
        seq INTEGER PRIMARY KEY, pid TEXT NOT NULL, action TEXT NOT NULL,
        motif TEXT NOT NULL, instant TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS mesure_sessions(
        id INTEGER PRIMARY KEY, debut TEXT, evenements INTEGER, avis INTEGER,
        blocages INTEGER, mesures INTEGER)""")
    # La première tranche inclut aussi les événements antérieurs à la migration.
    db.execute("INSERT OR IGNORE INTO mesure_sessions VALUES(1,NULL,0,0,0,0)")


def start(db):
    """Une borne exclusive par table, sans dépendre de l'horloge locale."""
    return db.execute("""INSERT INTO mesure_sessions(debut,evenements,avis,blocages,mesures)
        SELECT ?, (SELECT coalesce(max(seq),0) FROM events),
                  (SELECT coalesce(max(rowid),0) FROM reviews),
                  (SELECT coalesce(max(seq),0) FROM mesure_blocages),
                  (SELECT coalesce(max(seq),0) FROM mesure_tokens)""", (_now(),)).lastrowid


def record_tokens(db, pid, usage_id, input_tokens=None, cached_tokens=None, output_tokens=None):
    """Une mesure par appel, même si on rejoue la commande dans une autre session."""
    _pid(pid)
    if not isinstance(usage_id, str) or not re.fullmatch("[a-zA-Z0-9_.-]{1,128}", usage_id):
        raise ValueError("Identifiant de mesure opaque attendu.")
    valeurs = (input_tokens, cached_tokens, output_tokens)
    if all(n is None for n in valeurs) or any(
            n is not None and (type(n) is not int or not 0 <= n < 2**63) for n in valeurs):
        raise ValueError("Renseigner au moins un compteur entier positif ou nul.")
    if input_tokens is not None and cached_tokens is not None and cached_tokens > input_tokens:
        raise ValueError("Le cache est inclus dans les entrées.")
    cle = hashlib.sha256(usage_id.encode("ascii")).hexdigest()
    cur = db.execute("""INSERT INTO mesure_tokens(pid,cle,entree,cache,sortie,instant)
        VALUES(?,?,?,?,?,?) ON CONFLICT(cle) DO NOTHING""", (pid, cle, *valeurs, _now()))
    if cur.rowcount:
        return True
    ancien = db.execute("SELECT pid,entree,cache,sortie FROM mesure_tokens WHERE cle=?", (cle,))
    if tuple(ancien.fetchone()) != (pid, *valeurs):
        raise ValueError("Cette mesure existe déjà avec un dossier ou des compteurs différents.")
    return False


def blocked(db, pid, action, motif):
    _pid(pid, ouvrage=action == "rapport" or bool(db.execute(
        "SELECT 1 FROM events WHERE pid=?", (pid,)).fetchone()))
    if action not in ACTIONS or motif not in MOTIFS:
        raise ValueError("Action ou motif de blocage inconnu.")
    db.execute("INSERT INTO mesure_blocages(pid,action,motif,instant) VALUES(?,?,?,?)",
               (pid, action, motif, _now()))


def _horodatage(value):
    try:
        return datetime.fromisoformat(value).isoformat()
    except (ValueError, TypeError):
        return None


def _tokens(releves):
    def somme(champ):
        if releves and all(r[champ] is not None for r in releves):
            return sum(r[champ] for r in releves)
        return None

    entree, cache, sortie = map(somme, ("entree", "cache", "sortie"))
    return dict(mesures=len(releves), entree=entree, cache=cache, sortie=sortie,
                hors_cache=None if None in (entree, cache) else entree - cache,
                total=None if None in (entree, sortie) else entree + sortie)


def _stats(dossiers):
    traites = bloques = envoyes = confirmes = relus = accords = 0
    desaccords_historiques = 0
    for dossier in dossiers.values():
        statuts = {e["statut"] for e in dossier["evenements"]}
        blocage = bool(dossier["blocages"]) or bool(statuts & {"bloqué", "désaccord"})
        traites += bool(statuts or blocage or dossier["avis"])
        bloques += blocage
        envoyes += bool(statuts & {"non confirmé", "confirmé"})
        confirmes += "confirmé" in statuts
        avis = [a["concordance"] for a in dossier["avis"] if a["type"] == "échantillon"]
        if avis:
            relus += 1
            accords += avis[-1] == "oui"
            desaccords_historiques += "non" in avis
        dossier["tokens"] = _tokens(dossier["mesures"])

    def taux(n, d):
        return round(100 * n / d, 2) if d else None

    return dict(traites=traites, bloques=bloques, envoyes=envoyes, confirmes=confirmes,
                relus=relus, accords=accords, desaccords=relus - accords,
                desaccords_historiques=desaccords_historiques,
                taux_blocage=taux(bloques, traites), taux_confirmation=taux(confirmes, envoyes),
                taux_concordance=taux(accords, relus))


def _journal(db):
    bornes = list(db.execute("SELECT * FROM mesure_sessions ORDER BY id"))
    sessions = [dict(id=r[0], debut=_horodatage(r[1]), dossiers={}) for r in bornes]
    cumul = {}

    def dossier(collection, pid):
        return collection.setdefault(pid, dict(evenements=[], avis=[], blocages=[], mesures=[]))

    # Ne jamais relire les textes, références, empreintes ou identifiants de mesures.
    sources = (
        ("evenements", "SELECT seq,pid,instant,status FROM events ORDER BY seq"),
        ("avis", "SELECT rowid,pid,instant,position,kind,concordance FROM reviews ORDER BY rowid"),
        ("blocages", "SELECT seq,pid,instant,action,motif FROM mesure_blocages ORDER BY seq"),
        ("mesures", "SELECT seq,pid,instant,entree,cache,sortie FROM mesure_tokens ORDER BY seq"),
    )
    for i, (nom, sql) in enumerate(sources, 2):
        limites = [r[i] + 1 for r in bornes]
        for seq, pid, instant, *valeurs in db.execute(sql):
            _pid(pid, ouvrage=True)
            ligne = dict(seq=seq, instant=_horodatage(instant))
            if nom == "evenements":
                statut, = valeurs
                if statut not in STATUTS:
                    raise ValueError("Statut de dossier inconnu.")
                ligne.update(statut=statut)
            elif nom == "avis":
                position, genre, accord = valeurs
                if (genre not in ("initial", "échantillon") or (accord not in ("oui", "non")
                        and not (genre == "initial" and accord is None))
                        or type(position) is not int):
                    raise ValueError("Avis invalide.")
                ligne.update(position=position, type=genre, concordance=accord)
            elif nom == "blocages":
                action, motif = valeurs
                if action not in ACTIONS or motif not in MOTIFS:
                    raise ValueError("Blocage invalide.")
                ligne.update(action=action, motif=motif)
            else:
                entree, cache, sortie = valeurs
                ligne.update(entree=entree, cache=cache, sortie=sortie)
            session = sessions[bisect_right(limites, seq) - 1]
            for collection in (session["dossiers"], cumul):
                dossier(collection, pid)[nom].append(ligne)
    for session in sessions:
        session["statistiques"] = _stats(session["dossiers"])
    return dict(format_version=1, session_active=sessions[-1]["id"], sessions=sessions,
                cumul=_stats(cumul), tokens_par_dossier={k: v["tokens"] for k, v in cumul.items()})


def _rapport(journal):
    lignes = ["# Bilan local par dossier", "",
              "| Session | Traités | Bloqués | Blocage | Envois déclarés | Confirmés | Confirmation | Accords / relus | Concordance |",
              "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]

    def taux(valeur):
        return "inconnu" if valeur is None else f"{valeur:.2f} %".replace(".", ",")

    def ajouter(nom, s):
        lignes.append(f"| {nom} | {s['traites']} | {s['bloques']} | {taux(s['taux_blocage'])} "
                      f"| {s['envoyes']} | {s['confirmes']} | {taux(s['taux_confirmation'])} "
                      f"| {s['accords']} / {s['relus']} | {taux(s['taux_concordance'])} |")

    for session in journal["sessions"]:
        ajouter(session["id"], session["statistiques"])
    ajouter("Cumul", journal["cumul"])
    lignes.extend(["", "Chaque dossier compte une fois par indicateur et par période. "
                   "Le cumul déduplique les dossiers entre sessions. Un blocage résolu reste compté.",
                   "Le taux de blocage porte sur les dossiers traités. "
                   "La confirmation porte sur les envois déclarés localement, y compris les confirmations directes. "
                   "L’ouverture avant clic ne prouve aucun envoi.",
                   "La concordance retient le dernier avis de chaque dossier de l’échantillon relu. "
                   f"Dossiers avec au moins un désaccord dans cet échantillon depuis le début — "
                   f"{journal['cumul']['desaccords_historiques']}.", "",
                   "## Tokens déclarés par dossier, toutes sessions", "",
                   "| Dossier | Mesures | Entrée | Dont cache | Hors cache | Sortie | Total |",
                   "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"])
    for pid, valeurs in sorted(journal["tokens_par_dossier"].items()):
        champs = ("mesures", "entree", "cache", "hors_cache", "sortie", "total")
        cellules = [str(valeurs[k]) if valeurs[k] is not None else "inconnu" for k in champs]
        lignes.append(f"| {pid} | " + " | ".join(cellules) + " |")
    lignes.extend(["", "Le total additionne les entrées et sorties renseignées. "
                   "Une valeur manquante rend la somme concernée inconnue. "
                   "Ces relevés manuels ne suffisent pas à chiffrer un coût ou une économie.", ""])
    return "\n".join(lignes)


def _publier(folder, fichiers):
    # Verrouiller le répertoire cible par descripteur et préparer les deux fichiers
    # avant tout remplacement. Chaque renommage est atomique individuellement.
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    temporaires = {}
    try:
        for nom, contenu in fichiers.items():
            try:
                info = os.stat(nom, dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise ValueError("Lien ou fichier spécial de rapport refusé.")
            tmp = "." + nom + "." + secrets.token_hex(12)
            handle = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=fd)
            temporaires[nom] = tmp
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                stream.write(contenu)
        for nom, tmp in list(temporaires.items()):
            os.replace(tmp, nom, src_dir_fd=fd, dst_dir_fd=fd)
            del temporaires[nom]
    finally:
        try:
            for tmp in temporaires.values():
                os.unlink(tmp, dir_fd=fd)
        finally:
            os.close(fd)


def export(db, folder):
    """Produire les vues depuis une même transaction, sans modifier le journal."""
    journal = _journal(db)
    _publier(Path(folder), {"journal.json": json.dumps(journal, indent=2, ensure_ascii=False) + "\n",
                             "stats.md": _rapport(journal)})
    return journal

def motif(message):
    """N’enregistrer que des codes stables, jamais une URL, un nom ou un chemin."""
    texte = str(message).casefold()
    for code, indices in (
            ("domaine", ("domaine", "origine")),
            ("reservation", ("réservation", "horodatage")),
            ("doublon", ("doublon", "déjà traité", "déjà utilisée", "déjà confirmé", "déjà traités")),
            ("personne", ("nom potentiel", "coordinateur ambigu", "personne", "coordonnées")),
            ("preuve", ("accusé", "preuve", "relevé", "confirmation non concordante")),
            ("relecture", ("relecture", "concordance", "échantillon", "désaccord")),
            ("sources", ("source", "cordis", "fts", "consultation")),
            ("validation", ("validation", "clic humain", "accord")),
            ("mode", ("mode local", "mode assisté")),
            ("format", ("caractères", "rubrique", "champ", "format")),
            ("etat", ("tentative", "absence", "envoi déclaré", "recevable")),
            ("controle", ("contrôle", "formulaire", "chiffre"))):
        if any(mot in texte for mot in indices):
            return code
    return "autre"


def compteurs(usage):
    """Lire les compteurs d’une réponse individuelle, sans conserver la réponse."""
    if not isinstance(usage, dict):
        raise ValueError("Objet de compteurs attendu.")
    usage = usage.get("usage", usage)
    if not isinstance(usage, dict):
        raise ValueError("Compteurs absents.")
    choix = [(a, b) for a, b in (("input_tokens", "output_tokens"), ("prompt_tokens", "completion_tokens"))
             if a in usage or b in usage]
    if len(choix) != 1:
        raise ValueError("Compteurs ambigus ou absents.")
    entree, sortie = choix[0]
    details = usage.get(entree + "_details", {})
    if not isinstance(details, dict):
        raise ValueError("Compteur de cache illisible.")
    # Les fournisseurs qui ajoutent le cache séparément exigent une conversion explicite.
    if any(k.startswith("cache_") for k in usage):
        raise ValueError("Convention de cache ambiguë. Vérifier les compteurs du fournisseur.")
    a, c, b = usage.get(entree), details.get("cached_tokens"), usage.get(sortie)
    if "total_tokens" in usage and (type(a) is not int or type(b) is not int
                                    or type(usage["total_tokens"]) is not int or a + b != usage["total_tokens"]):
        raise ValueError("Total des compteurs incohérent.")
    return a, c, b
