#!/usr/bin/env python3
"""Contrôle du Markdown v6 destiné à Transparence Europe. Aucun dépôt."""
import argparse
import datetime
import re
import sys
from pathlib import Path

if __package__:
    from .privacy import _semble_personne, normaliser, possible_name
else:
    from privacy import _semble_personne, normaliser, possible_name

MAX_CHARS = 3800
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


def verifier_sources(lines, pid, errors):
    start = lines.index("## Sources")
    src = [line for line in lines[start + 1:] if line.strip()]
    if len(src) != 3:
        errors.append("Trois lignes de sources attendues.")
        return
    if src[0] != f"[1] https://cordis.europa.eu/project/id/{pid}/fr":
        errors.append("Source 1 incorrecte. Fiche CORDIS du projet exigée.")
    used = {"1"}
    if src[1] != "[2] Non utilisée":
        if not src[1].startswith("[2] ") or not URL_FTS.fullmatch(src[1][4:]):
            errors.append("Source 2 incorrecte. Export annuel FTS officiel exigé.")
        else:
            used.add("2")
    if src[2] != "[3] Non utilisée":
        errors.append("Source 3 non autorisée.")
    body = normaliser("\n".join(lines[:start])).replace("\\", "")
    # Le corps v6 est du texte simple avec des renvois numériques seulement.
    if LIEN_HORS_SOURCES.search(body) or re.search(r"[\[\]]", re.sub(r"\[[123]\]", "", body)):
        errors.append("Lien, adresse ou renvoi non autorisé dans le texte.")
    refs = set(re.findall(r"\[([123])\]", body))
    if refs != used:
        errors.append("Les renvois doivent correspondre aux sources utilisées.")


def texte_pour_noms(lines):
    """Séparer les rubriques et champs v6 sans couper le texte libre sur plusieurs lignes."""
    champs = tuple(nom + ": " for nom in CORDIS + FTS)
    contenu = []
    for line in lines:
        if line in RUBRIQUES:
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


def controler(path, projet=None):
    path = Path(path)
    return controler_texte(path, path.read_text(encoding="utf-8"), projet)


def controler_texte(path, text, projet=None):
    errors = []
    lines = text.splitlines()
    pid = projet or projet_depuis_nom(path)
    if not pid:
        errors.append("Nom attendu : TE-<ID>.md.")
        pid = ""
    elif path.name != f"TE-{pid}.md":
        errors.append(f"Nom attendu : TE-{pid}.md.")
    if not re.fullmatch(r"[0-9]{5,12}", pid):
        errors.append("Identifiant de projet incorrect.")
    n = len(text)
    if n > MAX_CHARS:
        errors.append(f"{n} caractères ; maximum {MAX_CHARS}.")
    if not lines or not lines[0].startswith("# "):
        errors.append("Le titre doit commencer par « # ».")
    elif pid and not lines[0].startswith(f"# {pid} — "):
        errors.append("Titre ou identifiant incorrect.")
    positions, valeurs = [], {}
    for label in CHAMPS + CORDIS + FTS:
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
    if "Date de vérification" in valeurs and not valid_date(valeurs["Date de vérification"]):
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
    if "## Sources" in lines:
        verifier_sources(lines, pid, errors)
    if "## Financement et calcul" in lines:
        start = lines.index("## Financement et calcul") + 1
        while start < len(lines) and not lines[start].strip():
            start += 1
        for j, name in enumerate(CORDIS):
            line = lines[start + j] if start + j < len(lines) else ""
            if not re.fullmatch(re.escape(name) + r": .+", line):
                errors.append(f"Ligne financière attendue : {name}.")
            elif name == "Convention" and pid and line != f"Convention: {pid}":
                errors.append("La convention ne correspond pas au projet.")
            elif name == "Coordinateur":
                label = line.split(": ", 1)[1]
                if label != "À vérifier sur la fiche officielle" and _semble_personne(label):
                    errors.append("Nom potentiel ou coordinateur ambigu. Arrêt pour révision.")
        if "## Objectifs et résultats" in lines:
            bloc = lines[start + len(CORDIS):lines.index("## Objectifs et résultats")]
            champs_fts = [line.split(": ", 1)[0] for line in bloc
                          if any(line.startswith(name + ": ") and line[len(name) + 2:].strip()
                                 for name in FTS)]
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
    if possible_name(texte_pour_noms(lines)):
        errors.append("Nom potentiel ou libellé ambigu. Arrêt pour révision.")
    return errors, n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file")
    ap.add_argument("--project")
    args = ap.parse_args(argv)
    try:
        errors, n = controler(args.file, args.project)
    except OSError as e:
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
