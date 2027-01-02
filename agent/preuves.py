"""Preuves locales reproductibles et rapprochement d’un accusé observé dans le navigateur."""
import hashlib
import json
import re
from datetime import datetime, timezone

if __package__:
    from . import garde
    from .vigilance import lire_json
else:
    import garde
    from vigilance import lire_json


def init(db):
    db.execute("""create table if not exists envois(
        seq integer primary key references attempts(seq), markdown_sha256 text not null,
        recu_sha256 text, observation_utc text)""")


def _sha(body):
    return hashlib.sha256(body).hexdigest()


def _json(doc):
    return (json.dumps(doc, ensure_ascii=False, indent=2) + "\n").encode()


def _path(folder, name):
    path = folder / name
    if path.is_symlink():
        raise ValueError("Lien de preuve interdit.")
    return path


def fiche(obj, version, eur):
    """Distinguer la lecture effective des fichiers et la déclaration du navigateur."""
    pid, c, f = obj["id"], obj["cordis"], obj["fts"]
    instant = obj["provenance"]["date_extraction_utc"]
    sources = [dict(item, lecture_locale_utc=instant, nature="export fourni") for item in obj["sources"]]
    sources.append({"url": f"https://cordis.europa.eu/project/id/{pid}/fr",
                    "consultation_declaree": obj.get("consultation"), "nature": "fiche en ligne"})
    verdict = "Bloqué" if obj["limites"] else "Calcul concordant, relecture requise"
    calcul = dict(unite="centime EUR", plafond=c["plafond"], cout=c["cout"], net=c["net"],
                  ecart=c["ecart"], formule="plafond moins somme des contributions nettes",
                  ligne_projet=[c["ligne_debut"], c["ligne"]],
                  contributions=[{"lignes": [o["ligne_debut"], o["ligne"]], "net": o["net"]}
                                 for o in c["organismes"]],
                  fts=f, regle_fts="Une référence comptée une fois. Comparer le révisé publié à la somme exacte de l’initial et de la variation. Conserver chaque résidu signé.")
    doc = dict(id=pid, version=version, verdict=verdict, limites=obj["limites"],
               sources=sources, calcul=calcul, releve_sha256=_sha(_json(obj)))
    lines = [f"# Preuve de calcul · {pid}", "", f"**{verdict}** · Kit {version}",
             "", "## Chiffres à rapprocher", "",
             f"- Plafond moins contributions nettes · {eur(c['plafond'])} − {eur(c['net'])} = {eur(c['ecart'])}",
             f"- Coût total · {eur(c['cout'])}",
             f"- Engagement initial · {eur(f['initial'])}. Variation · {eur(f['variation'])}. Révisé publié · {eur(f['revise'])}.",
             f"- Montant consommé publié · {eur(f['consomme'])}. Le solde final reste à vérifier.",
             "", "## Points à examiner", ""]
    lines.extend("- " + x for x in (obj["limites"] or ["Relire la fiche, les pièces et les résultats."]))
    lines += ["", "## Sources et dates", "", f"Lecture des exports locaux achevée le {instant} UTC.",
              "L’origine des fichiers fournis reste à vérifier."]
    for item in sources:
        label = item.get("sha256") or item.get("consultation_declaree") or "consultation inconnue"
        lines.append(f"- {item['nature']} · {item['url']} · {label}")
    lines += ["", "## Refaire le calcul", "", f"Projet CORDIS · lignes {c['ligne_debut']} à {c['ligne']}."]
    for o in calcul["contributions"]:
        lines.append(f"- Contribution nette · lignes {o['lignes'][0]} à {o['lignes'][1]} · {eur(o['net'])}")
    lines += ["", calcul["regle_fts"], "Ordre des colonnes · initial, variation, révisé, consommé."]
    for ref, row in f["references"].items():
        numbers = " · ".join(eur(n) for n in row["valeurs"])
        positions = ", ".join(f"{year} ligne {line}" for year, line in row["lignes"])
        lines.append(f"- {ref} · {positions} · {numbers}")
        a, b, total, _ = row["valeurs"]
        if None not in (a, b, total):
            ecart = total - (a + b)
            lines.append(f"  - {eur(a)} + ({eur(b)}) = {eur(a + b)}. "
                         f"Publié moins calculé = {eur(total)} − {eur(a + b)} = {eur(ecart)}.")
            if ref in f.get("arrondis", {}):
                lines.append("  - Compatible avec un arrondi à l’euro, à vérifier dans la source.")
    lines += ["", "Aucune conclusion sur la régularité du projet.", ""]
    return {"json": _json(doc), "md": "\n".join(lines).encode()}


def files(data, obj, version, eur, write=None):
    if obj.get("version_kit") != version:
        raise ValueError("Relevé d’une autre version. Refaire l’analyse.")
    folder = _path(data, "preuves")
    if write:
        folder.mkdir(exist_ok=True)
    for ext, body in fiche(obj, version, eur).items():
        path = _path(folder, obj["id"] + "." + ext)
        if write:
            write(path, body)
        elif not path.is_file() or path.read_bytes() != body:
            raise ValueError("Fiche de preuve absente ou modifiée. Refaire l’analyse.")


def check_duplicate(db, pid, data, shared=None):
    """Le journal et le fichier local sont toujours consultés, même avec un lecteur commun."""
    if db.execute("select 1 from events where pid=? and status='confirmé'", (pid,)).fetchone():
        raise ValueError("Doublon confirmé dans le journal.")
    path = _path(data, "deja-traites.json")
    lists = [lire_json(path.read_bytes())] if path.exists() else []
    if shared is not None:
        lists.append(shared())
    for ids in lists:
        if not isinstance(ids, list) or not all(isinstance(k, str) and re.fullmatch(r"(?=.{1,80}$)[A-Za-z0-9]{1,32}(?:-[A-Za-z0-9]{1,32})*", k)
                                                for k in ids):
            raise ValueError("Liste des dossiers déjà traités invalide.")
        if pid in ids:
            raise ValueError("Doublon dans la liste des dossiers déjà traités.")


def form_hash(path, text):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 16_000:
        raise ValueError("Capture du formulaire absente ou invalide.")
    form = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    if form != text:
        raise ValueError("Le contenu du formulaire diffère du Markdown contrôlé.")
    return _sha(form.encode())


def verify_receipt(db, pid, path, reference):
    row = db.execute("""select e.seq,s.instant,a.origin,v.markdown_sha256
        from events e join attempts a on e.seq=a.seq join envois v on e.seq=v.seq
        join events s on s.pid=e.pid and s.seq>e.seq and s.status='non confirmé'
        where e.pid=? order by e.seq desc, s.seq desc limit 1""", (pid,)).fetchone()
    if not row or not path.is_file() or path.is_symlink() or path.stat().st_size > 8192:
        raise ValueError("Accusé local absent ou incompatible. Ne pas renvoyer.")
    seq, start, origin, expected = row
    raw = path.read_bytes()
    recu = lire_json(raw)
    if not isinstance(recu, dict) or set(recu) != {
            "id", "reference", "etat", "url", "observe_le", "markdown_sha256"}:
        raise ValueError("Accusé incomplet ou champs non autorisés.")
    garde.page_url(recu["url"], origin)
    at = garde.timestamp(recu["observe_le"])
    if (recu["id"] != pid or recu["reference"] != reference or recu["etat"] != "enregistré"
            or recu["markdown_sha256"] != expected
            or not garde.timestamp(start) <= at <= datetime.now(timezone.utc)):
        raise ValueError("Confirmation non concordante. Ne pas renvoyer.")
    db.execute("update envois set recu_sha256=?, observation_utc=? where seq=?",
               (_sha(raw), at.isoformat(), seq))
