"""Filtre conservateur des suites de mots capitalisés. Relecture humaine obligatoire."""
import re
import unicodedata

# Une expression reconnue ne dispense jamais d'examiner le reste du texte.
TERMS = {
    "Plafond UE", "Engagement initial FTS", "Paiements FTS", "Variation FTS",
    "Export CORDIS", "Export FTS", "Aucun export FTS", "Aucun rapprochement FTS",
    "FTS anglais", "Fiche CORDIS", "Page FTS", "Montants FTS", "Données CORDIS",
    "Confiance Moyenne", "Financial Transparency System", "Horizon Europe",
    "Université Libre de Bruxelles", "Universite Libre de Bruxelles", "ULB",
    "Fraunhofer Gesellschaft", "AGORIA ASBL", "Project ID",
}
KNOWN = re.compile(r"(?<![\w'-])(?:" + "|".join(
    re.escape(t) for t in sorted(TERMS, key=lambda x: (-len(x), x))) + r")(?![\w'-])", re.I)
WORD = re.compile(r"\b[^\W\d_]+(?:['-][^\W\d_]+)*\b")


def possible_name(text):
    text = unicodedata.normalize("NFC", text).replace("’", "'")
    # Traiter les retours forcés Markdown et les espaces avant les libellés connus.
    text = re.sub(r"\\(?=[\r\n])", "", text)
    text = re.sub(r"\s+", " ", text)
    text = KNOWN.sub("|", text)
    end = None
    for word in WORD.finditer(text):
        token = word.group()
        if len(token) < 2 or not token[0].isupper():
            end = None
            continue
        if end is not None and text[end:word.start()] == " ":
            return True
        end = word.end()
    return False
