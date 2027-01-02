#!/usr/bin/env python3
"""Contrôle du Markdown v6 destiné à Transparence Europe. Aucun dépôt."""
import argparse
import datetime
import re
import sys
from pathlib import Path

if __package__:
    from .mission import IDENT, classement
    from .rapports import MAX_CHARS, ORDRE, LECTURE, reordonner
    from .privacy import _semble_personne, normaliser, possible_name, nom_url
else:
    from mission import IDENT, classement
    from rapports import MAX_CHARS, ORDRE, LECTURE, reordonner
    from privacy import _semble_personne, normaliser, possible_name, nom_url

CHAMPS = [
    "Date de vérification", "Modèle", "Constat", "Résultat du calcul",
    "Signalement associé", "Pertinence",
]
RUBRIQUES = [
    "## Conclusion", "## Financement et calcul", "## Objectifs et résultats",
    "## Pertinence et limites", "## Sources",
]
CORDIS = [
    "Convention", "Plafond UE", "Coût total", "Coordinateur",
    "Pays du coordinateur", "Début", "Fin", "Statut",
]
FTS = ["Engagement initial FTS", "Variation FTS", "Paiements FTS", "Part payée"]
CHOIX = {
    "Constat": [
        "Analyse simple", "Aucune anomalie détectée", "Signaler une anomalie",
        "Contre-expertise concordante", "Expliquée ou écartée",
    ],
    "Résultat du calcul": ["Calcul reproduit", "Contesté", "Indéterminé"],
    "Pertinence": [
        "Intérêt documenté", "Proportionnalité à examiner",
        "Impact à confirmer", "Données insuffisantes",
    ],
}


LIEN_HORS_SOURCES = re.compile(
    r"(?:[a-z][a-z0-9+.\-]*://|//|\b(?:https?|ftp|mailto|data|javascript|file|tel)\s*:|"
    r"@|\bwww\.|[\w-]+\.(?:[^\W\d_]{2,}|xn--[\w-]+)\b|"
    r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b|"
    r"\]\s*[:(\[]|&(?:#\w+|[a-z]+);|%[0-9a-f]{2}|<|>)", re.I)
URL_FTS = re.compile(
    r"https://ec\.europa\.eu/budget/financial-transparency-system/download/20[0-9]{2}_FTS_dataset_en\.csv")


def verifier_sources(lines, pid, errors, imposees=(), avis=None, brouillon=False):
    start = lines.index("## Sources")
    src = [line for line in lines[start + 1:] if line.strip()]
    if len(src) != 3:
        errors.append("Trois lignes de sources attendues.")
        return
    used = set()
    urls = set()
    before = lines[:start]
    body = normaliser("\n".join(before)).replace("\\", "")
    if LIEN_HORS_SOURCES.search(body) or re.search(r"[\[\]]", re.sub(r"\[[123]\]", "", body)):
        errors.append("Lien, adresse ou renvoi non autorisé dans le texte.")
    for num, line in enumerate(src, 1):
        if num > 1 and line == f"[{num}] Non utilisée":
            continue
        if not line.startswith(f"[{num}] "):
            errors.append("Numérotation de source incorrecte.")
            continue
        url = line[4:]
        try:
            cat = classement(url, imposees)
            if nom_url(url):
                errors.append(f"Nom potentiel dans la source [{num}]. Arrêt pour révision.")
        except ValueError as exc:
            errors.append(str(exc))
            continue
        if cat == "relecture humaine" and avis is not None:
            avis.append(f"Source [{num}] à soumettre à la relecture humaine.")
        if url in urls:
            errors.append("Sources dupliquées.")
        urls.add(url)
        if url.startswith("https://cordis.europa.eu/project/id/") and not re.fullmatch(
                rf"https://cordis\.europa\.eu/project/id/{re.escape(pid)}(?:/[a-z]{{2}})?", url):
            errors.append("Fiche CORDIS incohérente.")
        if ("_FTS_dataset_en.csv" in url and url.startswith("https://ec.europa.eu/")
                and not URL_FTS.fullmatch(url)):
            errors.append("Adresse d’export FTS incorrecte.")
        used.add(str(num))
        meta = [v for v in before if v.startswith(f"[{num}] Nature : ")]
        if f"[{num}] Fiche non consultée. Contributions nettes à vérifier." in before:
            if (not brouillon or num != 2 or url != f"https://cordis.europa.eu/project/id/{pid}/fr"
                    or meta or sum(x.count(f"[{num}]") for x in before) != 1):
                errors.append("Dossier bloqué • Fiche non consultée. Vérifier les contributions nettes avant remise.")
            continue
        if f"[{num}] Inaccessible. Aucune donnée retenue." in before:
            if num == 1 or meta or sum(x.count(f"[{num}]") for x in before) != 1:
                errors.append("Source inaccessible utilisée comme preuve.")
            continue
        match = re.fullmatch(r"\[\d\] Nature : \S.{1,100}\. Version : \S.{0,110}?\. "
                             r"(?:Extrait le (\d{4}-\d\d-\d\d)\. )?"
                             r"(?:Consulté le (\d{4}-\d\d-\d\d)|Consultation inconnue)\.",
                             meta[0]) if len(meta) == 1 else None
        if (not match or not (match[2] or brouillon)
                or any(not valid_date(jour) or jour > datetime.date.today().isoformat()
                       for jour in match.groups() if jour)):
            errors.append(f"Source [{num}] sans nature, version et date réelle valide.")
    if set(re.findall(r"\[([123])\]", body)) != used:
        errors.append("Les renvois doivent correspondre aux sources utilisées.")


def provenance_chiffres(lines, errors, cordis):
    # Les huit valeurs CORDIS et les quatre lignes FTS doivent rester seules.
    # Le renvoi du bloc suit immédiatement les valeurs, comme l’exige le site.
    for i, line in enumerate(lines):
        if not re.search(r"\d", line) or re.search(r"\[[123]\]", line):
            continue
        bloc = next((b for b in (CORDIS, FTS) if cordis and line.startswith(
            tuple(k + ": " for k in b))), None)
        if bloc:
            fin = i + len(bloc) - bloc.index(line.split(": ", 1)[0])
            if fin < len(lines) and re.match(r"\[[123]\](?:, \[[123]\]){0,2} ", lines[fin]):
                continue
        errors.append("Chiffre sans renvoi à une source.")


def texte_pour_noms(lines):
    """Séparer les rubriques et champs v6 sans couper le texte libre sur plusieurs lignes."""
    champs = tuple(nom + ": " for nom in CORDIS + FTS)
    contenu = []
    for line in lines:
        if line.startswith("Coordinateur: ") and not _semble_personne(line.split(": ", 1)[1]):
            contenu.append("|")
        elif line in RUBRIQUES:
            contenu.append("|")
        elif line.startswith(champs) or line.startswith("- "):
            contenu.append("|" + line)
        else:
            contenu.append(line)
    return "\n".join(contenu)


def valid_date(s):
    try:
        return datetime.date.fromisoformat(s).isoformat() == s
    except ValueError:
        return False


def projet_depuis_nom(path):
    m = re.fullmatch(r"TE-(.+)\.md", Path(path).name)
    return m.group(1) if m else None


def controler(path, projet=None, **options):
    path = Path(path)
    return controler_texte(path, path.read_bytes().decode("utf-8-sig"), projet, **options)


def controler_texte(path, text, projet=None, *, imposees=(), avis=None, lecture=False, brouillon=False):
    errors = []
    if len(text.encode()) > 16_384:
        errors.append("Fichier au-delà de la limite d’import.")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if lecture:
        if [l[3:] for l in text.splitlines() if l.startswith("## ")] != list(LECTURE):
            return ["Ordre de la version de lecture invalide."], len(text)
        text = reordonner(text, ORDRE)
    lines = text.splitlines()
    pid = projet or projet_depuis_nom(path)
    if not pid:
        errors.append("Nom attendu : TE-<ID>.md.")
        pid = ""
    elif path.name != f"TE-{pid}.md":
        errors.append(f"Nom attendu : TE-{pid}.md.")
    if not re.fullmatch(IDENT, pid) or len(pid) > 80:
        errors.append("Identifiant de projet incorrect.")
    n = len(text.encode("utf-16-le")) // 2
    if n > MAX_CHARS:
        errors.append(f"{n} caractères ; maximum {MAX_CHARS}.")
    if "\ufffd" in text or "\x00" in text:
        errors.append("Encodage du rapport invalide.")
    if not lines or not lines[0].startswith("# "):
        errors.append("Le titre doit commencer par « # ».")
    elif pid and not lines[0].startswith(f"# {pid} — "):
        errors.append("Titre ou identifiant incorrect.")
    positions, valeurs = [], {}
    cordis = any(l.startswith("Convention:") for l in lines) or any(
        "https://cordis.europa.eu/" in l for l in lines) and pid.isdecimal()
    for label in CHAMPS + (CORDIS + FTS if cordis else []):
        pattern = r"(?m)^[^\w\n]*" + re.escape(label) + r"\s*(?=[:—])"
        if len(re.findall(pattern, text, re.I)) != 1:
            errors.append(f"Champ absent ou répété : {label}.")
    for label in CHAMPS:
        found = [(i, l) for i, l in enumerate(lines) if l.startswith(f"- {label} — ")]
        if len(found) != 1:
            errors.append(f"Champ absent ou répété : {label}.")
        else:
            positions.append(found[0][0])
            valeurs[label] = found[0][1].split(" — ", 1)[1]
    if positions and positions != sorted(positions):
        errors.append("Ordre des champs incorrect.")
    if "Date de vérification" in valeurs and (not valid_date(valeurs["Date de vérification"])
            or valeurs["Date de vérification"] > datetime.date.today().isoformat()):
        errors.append("Date de vérification invalide.")
    if "Modèle" in valeurs and (not valeurs["Modèle"].strip() or len(valeurs["Modèle"]) > 60):
        errors.append("Modèle vide ou trop long.")
    for k, opts in CHOIX.items():
        if k in valeurs and valeurs[k] not in opts:
            errors.append(f"Valeur non autorisée : {k}.")
    flag = valeurs.get("Signalement associé", "")
    if flag and not re.fullmatch(r"Aucun|Contrôle automatique|#[1-9]\d*", flag):
        errors.append("Signalement associé invalide.")
    if valeurs.get("Constat") == "Contre-expertise concordante" and not str(flag).startswith("#"):
        errors.append("Une contre-expertise concordante exige un signalement numéroté.")
    if valeurs.get("Constat") == "Expliquée ou écartée" and flag == "Aucun":
        errors.append("Le constat expliqué ou écarté exige un signalement associé.")
    headings = [l for l in lines if l.startswith("##")]
    if headings != RUBRIQUES:
        errors.append("Les cinq rubriques sont absentes, répétées ou dans le mauvais ordre.")
    if flag != "Aucun" and valeurs.get("Constat") not in ("Contre-expertise concordante", "Expliquée ou écartée"):
        errors.append("Signalement incompatible avec le constat.")
    if headings == RUBRIQUES:
        indices = [lines.index(h) for h in headings]
        if [l for l in lines[1:indices[0]] if l.strip()] != [
                f"- {key} — {valeurs.get(key, '')}" for key in CHAMPS]:
            errors.append("En-tête non conforme.")
        if any(not "".join(lines[a+1:b]).strip() for a, b in zip(indices, indices[1:])):
            errors.append("Rubrique vide.")
        conclusion = " ".join(lines[indices[0]+1:indices[1]])
        if not re.search(r"Confiance : (Élevé|Moyen|Faible), car \S.{8,}", conclusion):
            errors.append("Degré de confiance absent ou injustifié.")
        provenance_chiffres(lines[indices[0]+1:indices[-1]], errors, cordis)
    if "## Sources" in lines:
        verifier_sources(lines, pid, errors, imposees, avis, brouillon)
    if cordis and "## Financement et calcul" in lines:
        start = lines.index("## Financement et calcul") + 1
        while start < len(lines) and not lines[start].strip():
            start += 1
        for j, name in enumerate(CORDIS):
            line = lines[start + j] if start + j < len(lines) else ""
            if not re.fullmatch(re.escape(name) + r": .+", line):
                errors.append(f"Ligne financière attendue : {name}.")
            elif name == "Convention" and pid and line != f"Convention: {pid}":
                errors.append("La convention ne correspond pas au projet.")
            elif name == "Statut":
                admis = {"Statut: SIGNED", "Statut: CLOSED", "Statut: TERMINATED"}
                if line not in admis and not (brouillon and line == "Statut: Indéterminé"):
                    errors.append("Statut non admis par le site.")
            elif name == "Coordinateur":
                label = line.split(": ", 1)[1]
                if label not in ("À vérifier sur la fiche officielle", "Non disponible") and _semble_personne(label):
                    errors.append("Nom potentiel ou coordinateur ambigu. Arrêt pour révision.")
        if "## Objectifs et résultats" in lines:
            bloc = lines[start + len(CORDIS):lines.index("## Objectifs et résultats")]
            champs_fts = [line.split(": ", 1)[0] for line in bloc
                          if any(line.startswith(name + ": ") and line[len(name) + 2:].strip()
                                 for name in FTS)]
            debut_fts = next((i for i, l in enumerate(bloc) if l.startswith(FTS[0] + ": ")), len(bloc))
            if any(re.search(r"\d[ \u00a0\u202f.'’]\d{3}(?:[ \u00a0\u202f.'’]\d{3})*(?:,\d+)? *€", l)
                   for l in bloc[debut_fts:]):
                errors.append("Montant FTS avec séparateur de milliers.")
            if champs_fts != FTS:
                errors.append("Lignes FTS absentes ou dans le mauvais ordre.")
    if re.search(r"<[^>\n]+>", text):
        errors.append("Balise ou gabarit restant.")
    if "**" in text or "```" in text:
        errors.append("Mise en forme non autorisée.")
    if any(re.match(r"\s*[•*]\s", l) or l.startswith("|") for l in lines):
        errors.append("Puce ou tableau non autorisé.")
    if "•" in text:
        errors.append("Puce • non autorisée.")
    if any(l.startswith("#") and l not in RUBRIQUES for l in lines[1:]):
        errors.append("Titre supplémentaire interdit.")
    if possible_name(texte_pour_noms(lines[:lines.index("## Sources")] if "## Sources" in lines else lines)):
        errors.append("Nom potentiel ou libellé ambigu. Arrêt pour révision.")
    return errors, n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file")
    ap.add_argument("--project")
    args = ap.parse_args(argv)
    try:
        avis = []
        errors, n = controler(args.file, args.project, avis=avis)
        for note in avis:
            print("Relecture", note)
    except (OSError, ValueError) as e:
        print(f"Erreur : {e}", file=sys.stderr)
        return 2
    print(f"Longueur : {n} caractères.")
    if errors:
        for e in errors:
            print("[ECART]", e)
        print(f"Bilan : {len(errors)} écart(s).")
        return 1
    print("Bilan : 0 écart(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
