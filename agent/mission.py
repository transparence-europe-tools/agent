"""Import local des copies françaises du site. Aucun texte reçu n'est exécutable."""
import re
import sys
import unicodedata
from urllib.parse import urlsplit, unquote


IDENT = r"[A-Za-z0-9]{1,32}(?:-[A-Za-z0-9]{1,32})*"
MAX_BYTES = 256_000


def verifier_url(url):
    if (not isinstance(url, str) or not re.fullmatch(r"https://[^\s<>\"\\\x00-\x1f]{1,792}", url)
            or "@" in url or re.search(r"[\x00-\x1f@\\]", unquote(url))):
        raise ValueError("Source HTTPS sans identifiants attendue.")
    parts = urlsplit(url)
    host = parts.hostname or ""
    if (parts.netloc.lower() != host or "." not in host or len(host) > 253
            or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", s)
                       for s in host.split("."))):
        raise ValueError("Adresse source invalide.")
    if host.split(".")[-2:] == ["chatgpt", "site"]:
        raise ValueError("Alerte : ancien hôte de transition interdit.")
    return host


def classement(url, imposees):
    host = verifier_url(url)
    if host == "europa.eu" or host.endswith(".europa.eu"):
        return "UE"
    return "mission" if url in imposees else "relecture humaine"


def champ(texte, label):
    vals = {s.strip() for s in re.findall(
        rf"(?im)^[ #*\t-]*(?:{label})[ *\t]*[:—][ *\t]*([^\n]+)", texte)}
    if len(vals) > 1:
        raise ValueError("Champ ambigu dans la mission.")
    return next(iter(vals), None)


def _carte(corps):
    """Le classement est un constat de lecture. Une carte ne réserve aucune mission."""
    lignes = [" ".join(ligne.split()) for ligne in corps.splitlines() if ligne.strip()]
    indices = [i for i, ligne in enumerate(lignes) if re.search(r"· *analyses publiées *·", ligne, re.I)]
    if not indices:
        return None
    i = indices[0]
    # Les badges « contrôle automatique » et « signalement citoyen » demandent
    # la consigne complète. Ne pas les convertir en première analyse.
    ligne = re.fullmatch(r"([0-9]{5,12}) *· *analyses publiées *· *0", lignes[i], re.I)
    if len(indices) != 1 or not ligne or i not in (0, 1) or i + 1 >= len(lignes):
        raise ValueError("Carte de classement ambiguë. Vérifier la mission complète.")
    statut = lignes[i + 1].casefold()
    if statut not in ("à analyser", "analyse en cours"):
        raise ValueError("Statut de classement absent ou incompatible.")
    return ligne[1], lignes[0] if i else None, statut == "analyse en cours"


def _premiere(corps, carte, fiche):
    # N'utiliser ni les chiffres du projet ni les exemples du modèle de réponse.
    lignes = re.sub(r"[ \t]+", " ", corps).casefold()
    etats = re.findall(r"(?m)^[ #*-]*(?:(?:statut|état)(?: du dossier| de la mission)? *[:—·] *)?"
                       r"(à analyser|analyse en cours|anomalie potentielle|corroborée|aucune anomalie en suspens)"
                       r" *(?:[·•]|$)", lignes)
    if "analyse en cours" in etats and not carte:
        raise ValueError("Analyse en cours. Carte complète requise pour la réanalyse locale.")
    libelle = r"(?:contributions?|analyses?)(?: publiées?)?"
    nombres = re.findall(rf"(?m)^[ #*-]*(?:([0-9]+|aucune) +{libelle}|"
                         rf"{libelle} *[:—·] *([0-9]+)) *(?:[·•]|$)", lignes)
    if carte or (fiche and etats and nombres):
        if (len(etats) != 1 or (not carte and etats[0] != "à analyser")
                or any((a or b) not in ("0", "aucune") for a, b in nombres)):
            raise ValueError("Statut ou nombre de contributions contradictoire.")
        return True
    return False


def lire(texte, identifiant=None):
    if not texte.strip() or len(texte.encode()) > MAX_BYTES or "\x00" in texte:
        raise ValueError("Mission vide, trop grande ou invalide.")
    texte = unicodedata.normalize("NFC", texte.lstrip("\ufeff")).replace("\r", "")
    # Isoler la copie brute sans en extraire de chiffre avant le calcul indépendant.
    annonces = re.findall(r"(?im)^[ #*\t-]*(?:signalement initial|contribution initiale)\s+#(\d+)", texte)
    blocs = re.split(r"(?im)^[ \t#*]*(?:signalement initial|contribution initiale)"
                     r"(?:[ \t]+(?=#)[#][1-9]\d*)?[ \t*]*(?:[:—][ \t]*|$)", texte)
    if len(blocs) > 2 or (len(blocs) == 2 and not blocs[1].strip()):
        raise ValueError("Signalement absent ou multiple.")
    texte, initial = blocs[0], blocs[1].strip() if len(blocs) == 2 else None
    # Le gabarit de réponse contient de faux exemples, parfois une autre liste de champs.
    corps = re.split(r"(?i)Modèle exact\s*:|Réponds en français\. Crée obligatoirement|"
                     r"Réponds directement dans le chat", texte, maxsplit=1)[0]
    corps = corps.replace("\u00a0", " ").replace("\u202f", " ")
    ids = set(re.findall(rf"(?im)^[ #*\t-]*(?:dossier|identifiant(?: du dossier)?|"
                         rf"id|convention)[ *\t]*[:—][ *\t]*({IDENT})(?=\s|$)", corps))
    ids.update(re.findall(rf"(?im)^# ({IDENT}) — ", texte))
    ids.update(re.findall(rf"\bTE-({IDENT})\.md\b", texte, re.I))
    carte = _carte(corps)
    if carte:
        ids.add(carte[0])
    entete = None
    entetes = re.findall(r"(?i)fiche CORDIS de ", corps)
    if entetes:
        # Vérifier la convention de la fiche principale, sans confondre une
        # seconde URL de comparaison avec un second dossier à traiter.
        entete = re.search(r"(?i)fiche CORDIS de ([^·\n]{1,200})· *([0-9]{5,12}) *·[^\n]{1,1500}?· *"
                           r"https://cordis\.europa\.eu/project/id/([0-9]{5,12})(?:/fr)?\.?(?=\s|$)", corps)
        if not entete or len(entetes) != 1:
            raise ValueError("En-tête CORDIS ambigu ou incomplet.")
        ids.update(entete.group(2, 3))
    if identifiant:
        ids.add(identifiant)
    if re.search(r"(?im)^(?:ID|Identifiant|Convention|Dossier)\s*:\s*[^\n]+", corps):
        for val in re.findall(r"(?im)^(?:ID|Identifiant|Convention|Dossier)[ \t]*:[ \t]*([^\n]+)", corps):
            if not re.fullmatch(IDENT, val.strip()):
                raise ValueError("Identifiant de dossier non valide.")
    if len(ids) != 1:
        raise ValueError("Identifiant absent ou contradictoire. Vérifier la fiche, préciser --id.")
    pid = ids.pop()
    if len(pid) > 80 or not re.fullmatch(IDENT, pid):
        raise ValueError("Identifiant de dossier non valide.")
    transport = re.search(r"Audit citoyen\s*•\s*(.*?) \(([^()\n]+)\)\.", corps, re.I)
    pays = champ(corps, "pays(?: du coordinateur)?") or (transport[2] if transport else None)
    programme = champ(corps, "programme") or ("Transport" if transport else None)
    noms = [n for n in (champ(corps, "projet|acronyme"), entete[1].strip() if entete else None,
                        carte[1] if carte else None) if n]
    if len({n.casefold() for n in noms}) > 1 or (transport and (carte or entete)):
        raise ValueError("Plusieurs projets dans la même copie.")
    nom = noms[0] if noms else transport[1] if transport else None
    urls = list(dict.fromkeys(u.rstrip(".,;:!)]") for u in re.findall(r'https?://[^\s<>"\]]+', corps)))
    for url in urls:
        verifier_url(url)
    types = set()
    for valeur in re.findall(r"(?im)^[ #*\t-]*(?:type(?: de (?:la )?mission| d[’']analyse)?|mission|nature de la mission)"
                             r"[ *\t]*[:—][ *\t]*([^\n]*)", corps):
        type_lu = valeur.lower().replace("‑", "-").replace("contre expertise", "contre-expertise").strip(" .")
        if type_lu not in ("première analyse", "contre-expertise"):
            raise ValueError("Type de mission inconnu.")
        types.add(type_lu)
    # Une mention dans un exemple du guide ne constitue pas un intitulé.
    contre = re.findall(r"(?im)(?:^[ #*\t-]*|(?<=\.)[ \t]+)contre[- ‑]expertise(?: indépendante)?"
                        r"(?=[ \t]*(?:[.:—(#]|$))[ \t:—(]*(?:#([0-9]+))?", corps)
    if contre or re.search(r"(?i)\bcontre[- ‑]expertise indépendante\. Refaire le calcul à partir des données primaires\.", corps):
        types.add("contre-expertise")
    if re.search(r"(?im)^[ #*\t-]*première analyse\b", corps):
        types.add("première analyse")
    if _premiere(corps, carte, entete) or re.search(
            r"(?i)\bpremière analyse\. Documenter les étapes et citer les lignes sources\.", corps):
        types.add("première analyse")
    if not types and transport:
        types.add("première analyse")
    if len(types) != 1:
        raise ValueError("Type de mission inconnu ou contradictoire.")
    type_mission = types.pop()
    if initial and type_mission != "contre-expertise":
        raise ValueError("Signalement réservé à une contre-expertise.")
    numeros = {n for n in contre if n}
    numeros.update(re.findall(r"(?im)^[ #*\t-]*signalement(?: associé)?[ \t:—(]*#([0-9]+)", corps))
    numeros.update(annonces)
    if len(numeros) > 1 or any(not re.fullmatch("[1-9][0-9]{0,17}", n) for n in numeros):
        raise ValueError("Numéros de signalement contradictoires.")
    numero = next(iter(numeros), None)
    if numero and type_mission != "contre-expertise":
        raise ValueError("Numéro de signalement incompatible avec une première analyse.")
    valeurs = {}
    for cle, forme in (("plafond", r"plafond(?: UE)?|contribution maximale de l['’]UE dans l['’]export CORDIS"),
                       ("cout", r"coût total"), ("initial", r"rapport 2020|estimation initiale|initial"),
                       ("final", r"novembre 2025|estimation finale|final")):
        hits = re.findall(rf"(?i)(?:{forme})[ \t]*[:—][ \t]*([0-9]+(?:[ \u00a0\u202f]\d{{3}})*(?:[.,]\d+)?)", corps)
        if len(set(hits)) > 1:
            raise ValueError("Montants annoncés contradictoires.")
        if hits:
            valeurs[cle] = "".join(hits[0].split()).replace(",", ".")
    match = re.search(r"(?i)Contributions nettes en euros dans l’ordre du CSV\n([0-9+., \t]+)", corps)
    if match:
        parts = [x.strip().replace(",", ".") for x in match[1].split("+")]
        if not all(re.fullmatch(r"[0-9]{1,18}(?:\.[0-9]{1,2})?", x) for x in parts):
            raise ValueError("Liste de contributions ambiguë.")
        valeurs["contributions"] = parts
    return dict(id=pid, projet=nom, programme=programme, pays=pays, type=type_mission,
                chiffres=valeurs, sources=urls, consignes=texte, initial=initial, numero=numero,
                carte=bool(carte), en_cours=bool(carte and carte[2]))


def importer(path, identifiant=None):
    if str(path) == "-":
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    elif path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_BYTES:
        raw = path.read_bytes()
    else:
        raise ValueError("Mission locale UTF-8 attendue.")
    return lire(raw.decode("utf-8-sig"), identifiant)


def resume(m):
    # Ne rien injecter du texte libre (consignes, noms, en-têtes distants) dans le contexte.
    programme = m["programme"]
    if programme not in ("Horizon Europe", "Horizon 2020", "FP7", "FP6", "FP5", "Transport"):
        programme = "à confirmer"
    pays = m["pays"] if re.fullmatch("[A-Z]{2}", m["pays"] or "") else "à confirmer"
    return dict(id=m["id"], type=m["type"], chiffres=m["chiffres"], programme=programme, pays=pays,
                sources=len(m["sources"]), consignes_caracteres=len(m["consignes"]),
                carte=m["carte"], en_cours=m["en_cours"])
