"""Filtre conservateur des libellés et du texte libre. Relecture humaine obligatoire."""
import re
import unicodedata

# Libellés complets seulement. Une forme juridique isolée ne prouve rien.
ORGANISATIONS = {
    "Université Libre de Bruxelles", "Universite Libre de Bruxelles", "ULB",
    "Fraunhofer Gesellschaft", "AGORIA ASBL",
}
TERMS = ORGANISATIONS | {
    "Plafond UE", "Engagement initial FTS", "Paiements FTS", "Variation FTS",
    "Export CORDIS", "Export FTS", "Aucun export FTS", "Aucun rapprochement FTS",
    "FTS anglais", "Fiche CORDIS", "Page FTS", "Montants FTS", "Données CORDIS",
    "Confiance Moyenne", "Financial Transparency System", "Horizon Europe",
    "Project ID",
}
KNOWN = re.compile(r"(?<![\w'-])(?:" + "|".join(
    re.escape(t) for t in sorted(TERMS, key=lambda x: (-len(x), x))) + r")(?![\w'-])", re.I)
WORD = re.compile(r"[^\W\d_]+(?:['-][^\W\d_]+)*")
TITLE = re.compile(
    r"\b(?:(?:dr|dre|docteur|docteure|mme|mlle|madame|monsieur|mr|mrs|ms|"
    r"pr|prof|professeur|professeure|sir|maître|maitre)\b|m\.)", re.I)
LEGAL = re.compile(
    r"(?:sarl|sas|sasu|srl|sa|asbl|gmbh|ag|bv|nv|plc|llc|ltd|limited|inc|society|sprl)", re.I)
INSTITUTION = re.compile(
    r"(?:université|universite|university|institut|institute|laboratoire|"
    r"fondation|foundation|association|société|societe|entreprise|coopérative)", re.I)
PARTICLE = re.compile(r"(?:d|de|del|des|di|du|da|der|van|von|la|le|el|al|bin|ben)", re.I)


def normaliser(text):
    text = unicodedata.normalize("NFKC", text).replace("’", "'")
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    text = re.sub(r"\\(?=[\r\n])", "", text)
    return " ".join(text.split())


def _semble_personne(label):
    """Champ d'organisme seulement. Refuser aussi les libellés indécidables."""
    label = normaliser(label)
    if not label or TITLE.search(label):
        return True
    if label.casefold() in {org.casefold() for org in ORGANISATIONS}:
        return False
    # Un seul terme distinctif avec un marqueur explicite. Ne jamais retirer
    # le suffixe avant de compter les mots (même en minuscules).
    pieces = label.split()
    if len(pieces) != 2:
        return True
    first, last = pieces
    if LEGAL.fullmatch(last):
        stem = first
    elif INSTITUTION.fullmatch(first):
        stem = last
    else:
        return True
    return not (len(stem) > 1 and stem.isalpha() and not PARTICLE.fullmatch(stem)
                and not LEGAL.fullmatch(stem) and not INSTITUTION.fullmatch(stem))


def possible_name(text):
    """Titres, initiales, particules et suites capitalisées dans la prose."""
    text = normaliser(text)
    if TITLE.search(text):
        return True
    # Garder le contexte précédent des sociétés pour ne pas masquer un nom
    # ajouté devant une raison sociale reconnue.
    text = KNOWN.sub(lambda m: m.group() if LEGAL.fullmatch(m.group().split()[-1]) else "|", text)
    previous = None
    end = 0
    for word in WORD.finditer(text):
        token = word.group()
        if previous:
            gap = text[end:word.start()]
            if not re.fullmatch(r"[\s*_~`#,'\-–‑/]*", gap) and not (
                    len(previous.group()) == 1 and gap.strip() == "."):
                previous = None
        end = word.end()
        if previous and PARTICLE.fullmatch(token) and token.islower():
            continue
        if previous and (token[0].isupper() or LEGAL.fullmatch(token)):
            if _semble_personne(previous.group() + " " + token):
                return True
        if token[0].isupper() and token != "À":
            previous = word
        else:
            previous = None
    return False
