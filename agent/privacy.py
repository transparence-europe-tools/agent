"""Filtre conservateur des libellés et du texte libre. Relecture humaine obligatoire."""
import re
import unicodedata
from urllib.parse import unquote, urlsplit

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



# Indices complémentaires, jamais une liste exhaustive ni un motif d'autorisation.
PATRONYMES = frozenset("""
dupont dupond durand martin curie lefevre bernard dubois leroy moreau
lambert robert richard petit simon thomas laurent garcia lopez schmidt muller meyer
smith jones johnson brown williams wilson peeters janssens janssen maes dumont
fontaine legrand mercier rousseau leclerc morel michel lemoine rossi
""".split())
PRENOMS = frozenset("""
jean jeanne paul pierre marie anne elise elina louis lucie julie jacques claire
sophie pascal philippe catherine alice marc luc lea julien nicolas antoine marcel
camille francois charles emma anna john jane david helene stephane marceline
""".split())
CONTEXTE = re.compile(
    r"\b(?:(?:signe[e]?|redige[e]?|prepare[e]?|presente[e]?|relu[e]?|valide[e]?) par\b|"
    r"(?:personne de contact|signataire|auteur|autrice|responsable|contact|prenom|"
    r"nom(?: (?:de famille|du responsable|de la responsable))?|directeur|directrice|"
    r"beneficiaire physique|coordinateur individuel)\s*[:=—])\s*"
    r"(?!\s*(?:inconnue?|indeterminee?|non (?:renseigne[e]?|disponible)|a confirmer)\b)\S")
SECTEURS = set("""
universite universitat university institut institute ecole polytechnique ecoles
faculte centre center research recherche recherches developpement sciences science technologie
technologique technologies innovation laboratoire laboratoires hospitalier hopital
national nationale europeen europeenne libre federal federale royal royale
appliquees superieure international internationale groupe group solutions europe systems
services industries industrie consulting conseil ingenierie engineering energy energie
digital medical medicale transport transports travaux publics construction constructions
aeronautique aerospace materiaux advanced association fondation
""".split())
LIAISONS = set("de d des du et en pour la le les l of the for and fur zu van".split())


def simplifier(text):
    return "".join(x for x in unicodedata.normalize("NFKD", normaliser(text).casefold())
                   if not unicodedata.combining(x))


def _semble_personne(label):
    """Exiger une forme sociale ou institutionnelle et un libellé non ambigu."""
    label = normaliser(label)
    if not label or TITLE.search(label):
        return True
    if label.casefold() in {org.casefold() for org in ORGANISATIONS}:
        return False
    label = re.sub(r"(?i)\b(?:[a-z]\.){2,6}$", lambda m: m[0].replace(".", ""), label)
    if not re.fullmatch(r"[\wÀ-ÿ&' -]+", label) or "_" in label:
        return True
    mots = re.findall(r"[^\W_]+", simplifier(label))
    if len(mots) < 2 or set(mots) & (PRENOMS | PATRONYMES):
        return True
    juridique = LEGAL.fullmatch(mots[-1])
    if juridique:
        mots.pop()
    elif not (INSTITUTION.fullmatch(mots[0]) or mots[0] in {"universitat", "ecole", "centre", "faculte"}
              or mots[-1] in {"university", "institute"}):
        return True
    marque = []
    for mot in mots:
        if LEGAL.fullmatch(mot):
            return True
        if mot in LIAISONS or mot in SECTEURS or INSTITUTION.fullmatch(mot):
            continue
        if len(mot) < 2 or PARTICLE.fullmatch(mot):
            return True
        marque.append(mot)
    # Deux mots distinctifs inconnus pourraient être un prénom et un patronyme.
    return len(marque) > 1 or not marque and len(mots) < 2


def nom_url(url):
    """Décoder aussi les chemins, paramètres et fragments des sources imposées."""
    for _ in range(4):
        try:
            clair = unquote(url, errors="strict")
        except UnicodeError:
            return True
        if clair == url:
            break
        url = clair
    contenu = simplifier(url).replace("+", " ")
    if re.search(r"[%@\\\x00-\x1f]", contenu):
        return True
    mots = set(re.findall(r"[a-z]+", contenu))
    if mots & (PATRONYMES | PRENOMS | {"contact", "contacts", "person", "persons", "personne",
            "personnes", "people", "staff", "profil", "profile", "chercheur", "researcher",
            "auteur", "author", "prenom", "nom", "firstname", "lastname", "surname", "signataire"}):
        return True
    lien = urlsplit(contenu)
    parties = lien.path.split("/") + re.split("[&=]", lien.query + "&" + lien.fragment)
    for partie in parties:
        if partie == "cordis-horizonprojects-csv.zip" and lien.hostname == "cordis.europa.eu":
            continue
        base = re.sub(r"\.(?:html?|pdf|txt|csv|xml|json|docx?|xlsx?)$", "", partie)
        if re.fullmatch(r"[a-z]+(?:[ ._-][a-z]+){1,3}", base) and not (
                set(re.findall("[a-z]+", base)) & (SECTEURS | {
                    "rapport", "rapports", "report", "fiche", "projet", "project", "projects",
                    "audit", "document", "documents", "source", "archive", "archives",
                    "download", "financial", "transparency", "exemple", "europe", "budget", "data", "public", "test", "essai"})):
            return True
    return False


def _indice(text):
    simple = simplifier(text)
    mots = set(re.findall(r"[a-z]+", simple))
    if mots & (PRENOMS | PATRONYMES) or TITLE.search(text) or CONTEXTE.search(simple):
        return True
    for ligne in text.splitlines():
        ligne = ligne.strip(" *|.,«»()")
        if re.fullmatch(r"[^\W\d_]{3,}", ligne) and simplifier(ligne) not in {
                "inconnu", "inconnue", "indetermine", "indeterminee", "aucun", "aucune",
                "neant", "ulb", "cordis", "fts", "simulation"}:
            return True
        if re.fullmatch(r"[^\W\d_]+ [^\W\d_]+", ligne) and ligne.islower() and not (
                set(simplifier(ligne).split()) & (SECTEURS | {"a", "non", "aucun", "donnees",
                    "montant", "objectifs", "projet", "resultats", "calcul", "analyse", "test"})):
            if _semble_personne(ligne):
                return True
        if re.search(r"(?i)\b(?:cite|mentionne|remercie|selon|rencontre) +"
                     r"(?!(?:la|le|les|un|une|des|ce|cette|ces|du|de|notre|son|sa)\b)"
                     r"[^\W\d_]+(?: [^\W\d_]+)?(?:[.,;]|$)", ligne):
            return True
    return False


def possible_name(text):
    """Titres, initiales, particules et suites capitalisées dans la prose."""
    if KNOWN.fullmatch(normaliser(text)):
        return False
    if _indice(text):
        return True
    text = normaliser(text)
    if not _semble_personne(text):
        return False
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
