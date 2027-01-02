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
    ids = set(re.findall(rf"(?im)^[ #*\t-]*(?:dossier|identifiant(?: du dossier)?|"
                         rf"id|convention)[ *\t]*[:—][ *\t]*({IDENT})(?=\s|$)", corps))
    ids.update(re.findall(rf"(?im)^# ({IDENT}) — ", texte))
    ids.update(re.findall(rf"\bTE-({IDENT})\.md\b", texte, re.I))
    entete = re.search(rf"(?i)fiche CORDIS de (.*?) · ({IDENT}) · .*? · "
                       rf"https://cordis\.europa\.eu/project/id/({IDENT})\b", corps)
    if entete:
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
    nom = champ(corps, "projet|acronyme") or (transport[1] if transport else entete[1] if entete else None)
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
    if re.search(r"(?im)^[ #*\t-]*contre[- ‑]expertise\b", corps):
        types.add("contre-expertise")
    if re.search(r"(?im)^[ #*\t-]*première analyse\b", corps):
        types.add("première analyse")
    if not types and transport:
        types.add("première analyse")
    if len(types) != 1:
        raise ValueError("Type de mission inconnu ou contradictoire.")
    type_mission = types.pop()
    if initial and type_mission != "contre-expertise":
        raise ValueError("Signalement réservé à une contre-expertise.")
    numeros = set(re.findall(r"(?im)^(?:[ #*\t-]*contre[- ‑]expertise(?: indépendante)?|"
                             r"[ #*\t-]*signalement(?: associé)?)[ \t:—(]*#([1-9]\d*)", corps))
    numeros.update(annonces)
    if len(numeros) > 1 or any(not re.fullmatch("[1-9][0-9]{0,17}", n) for n in numeros):
        raise ValueError("Numéros de signalement contradictoires.")
    numero = next(iter(numeros), None)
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
                chiffres=valeurs, sources=urls, consignes=texte, initial=initial, numero=numero)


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
                sources=len(m["sources"]), consignes_caracteres=len(m["consignes"]))
