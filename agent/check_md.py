#!/usr/bin/env python3
"""Contrôle du Markdown v6 destiné à Transparence Europe. Aucun dépôt."""
import argparse
import datetime
import re
import sys
from pathlib import Path

if __package__:
    from .privacy import possible_name
else:
    from privacy import possible_name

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


def texte_pour_noms(lines):
    """Séparer les rubriques et champs v6 sans couper le texte libre sur plusieurs lignes."""
    champs = tuple(nom + ": " for nom in CORDIS + FTS)
    contenu = []
    for line in lines:
        if line in RUBRIQUES:
            contenu.append("|")
        elif line.startswith(champs):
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
    n = len(text)
    if n > MAX_CHARS:
        errors.append(f"{n} caractères ; maximum {MAX_CHARS}.")
    if not lines or not lines[0].startswith("# "):
        errors.append("Le titre doit commencer par « # ».")
    elif pid and not lines[0].startswith(f"# {pid} — "):
        errors.append("Titre ou identifiant incorrect.")
    positions, valeurs = [], {}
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
        src = [l for l in lines[lines.index("## Sources") + 1:] if l.strip()]
        if len(src) != 3:
            errors.append("Trois lignes de sources attendues.")
        used = set()
        for i, l in enumerate(src, 1):
            m = re.fullmatch(r"\[(\d)\] (.+)", l)
            if not m or m.group(1) != str(i):
                errors.append(f"Ligne de source {i} incorrecte.")
                continue
            url = m.group(2)
            if url == "Non utilisée" and i > 1:
                continue
            used.add(i)
            if not re.fullmatch(r"https://\S+", url) or len(url) > 800:
                errors.append(f"Source {i} : URL HTTPS invalide.")
        body = "\n".join(lines[:lines.index("## Sources")])
        refs = {int(x) for x in re.findall(r"\[(\d+)\]", body)}
        if not refs:
            errors.append("Aucun renvoi vers les sources dans le texte.")
        if refs - used:
            errors.append("Renvoi vers une source absente ou non utilisée.")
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
        bloc = "\n".join(lines[start:start + 40])
        for name in FTS:
            if not re.search(r"^" + re.escape(name) + r": .+$", bloc, re.M):
                errors.append(f"Ligne FTS attendue : {name}.")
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
