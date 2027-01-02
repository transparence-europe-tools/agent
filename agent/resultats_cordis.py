"""Projection fermée des rubriques publiques du projet. Aucun lien de la page n'est suivi."""
from datetime import date
from hashlib import sha256
from html.parser import HTMLParser
import re

if __package__:
    from . import cordis_http
    from .eurio import maintenant
    from . import te
else:
    import cordis_http
    from eurio import maintenant
    import te

# L'extraction décrit des mentions, jamais l'atteinte d'un objectif.
_THEMES = {
    "fabrication": (r"manufacturing as a service", "fabrication en tant que service"),
    "resilience": (r"industrial resilience", "résilience industrielle"),
    "approvisionnement": (r"supply chain resilience", "résilience des approvisionnements"),
    "energie": (r"energy efficiency", "efficacité énergétique"),
    "climat": (r"climate change", "changement climatique"),
    "sante": (r"public health", "santé publique"),
    "mobilite": (r"sustainable mobility", "mobilité durable"),
    "circulaire": (r"circular economy", "économie circulaire"),
}
_TRAVAUX = {
    "alpha": (r"alpha version of the (?:[\w-]+ ){0,3}platform", "plateforme alpha"),
    "pilotes": (r"pilot demonstrations?", "démonstrations pilotes"),
    "prototype": (r"prototypes?", "prototype"),
    "essais": (r"clinical trials?", "essais cliniques"),
    "donnees": (r"datasets?", "jeux de données"),
}
_TITRES = {
    "alpha models": "modèles alpha", "beta models": "modèles bêta",
    "resilience framework": "cadre de résilience", "data management plan": "plan de gestion des données",
    "dissemination plan": "plan de diffusion", "final report": "rapport final",
}
_CATEGORIES = {"Documents, reports": "documents", "Other": "autres", "Websites, patent fillings, videos etc.": "medias"}
_PERIODE = re.compile(r"Reporting period: (\d{4}-\d\d-\d\d) to (\d{4}-\d\d-\d\d)", re.ASCII)


def _mentions(texte, lexique):
    return [cle for cle, (motif, _) in lexique.items() if re.search(rf"\b{motif}\b", texte, re.I)]


class _Suivi(HTMLParser):
    """Cibler les blocs de l'article, en excluant les publications et les notices d'auteurs."""

    def __init__(self, rubrique):
        super().__init__()
        self.rapport = rubrique == "reporting"
        self.canoniques = []
        self.fin = self.article = self.section = self.livrables = False
        self.article_lu = False
        self.ignore = self.capture = self.titre = None
        self.periode = self.cloture = None
        self.mentions = {}
        self.groupes = {}
        self.exemples = set()

    def handle_starttag(self, tag, attrs):
        if self.ignore:
            te.require(tag != self.ignore, "Bloc ignoré imbriqué.")
            return
        te.require(not self.fin, "Contenu après la fin de page.")
        if tag in ("script", "style", "template", "noscript", "iframe"):
            self.ignore = tag
            return
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if tag == "link" and a.get("rel") == "canonical":
            te.require(len(a) == len(attrs), "Adresse ambiguë.")
            self.canoniques.append(a.get("href"))
        if tag == "article":
            te.require(not self.article and not self.article_lu, "Article multiple ou imbriqué.")
            self.article = True
        if not self.article and tag == "div" and "c-project-info__status" in classes:
            te.require(not self.capture and self.cloture is None, "Statut ambigu.")
            self.capture = (tag, "statut")
            self.fragments = []
            return
        if not self.article:
            return
        if self.capture:
            if tag == "br":
                self.fragments.append(" ")
            te.require(tag != self.capture[0], "Contenu imbriqué.")
            return
        if tag == "section":
            self.section = "c-presults__section" in classes
        if self.rapport:
            if tag == "p":
                self.capture = (tag, "periode")
            elif tag == "div" and "c-article__text" in classes:
                self.capture = (tag, "contenu")
        elif self.section:
            if tag == "h3":
                self.capture = (tag, "section")
            elif self.livrables and tag == "a" and a.get("href"):
                self.capture = (tag, "lien")
        if (self.rapport or self.livrables) and tag == "span" and "c-collapse__title" in classes:
            self.capture = (tag, "titre")
        if self.capture:
            self.fragments = []

    def handle_data(self, data):
        if self.capture and not self.ignore:
            self.fragments.append(data)

    def handle_endtag(self, tag):
        if self.ignore:
            if tag == self.ignore:
                self.ignore = None
            return
        if tag == "html":
            self.fin = True
        if tag in ("article", "section"):
            te.require(not self.capture, "Bloc incomplet.")
            self.section = self.livrables = False
            self.titre = None
            if tag == "article":
                self.article = False
                self.article_lu = True
        if self.capture and self.capture[0] == tag:
            _, champ = self.capture
            self.capture = None
            texte = " ".join("".join(self.fragments).split())
            self._extraire(champ, texte)

    def _extraire(self, champ, texte):
        if champ == "statut":
            self.cloture = texte == "Project closed"
        elif champ == "section":
            self.livrables = texte == "Deliverables"
        elif champ == "periode" and texte.startswith("Reporting period:"):
            m = _PERIODE.fullmatch(texte)
            te.require(m and self.periode is None and date.fromisoformat(m[1]) <= date.fromisoformat(m[2]),
                       "Période de rapport ambiguë.")
            self.periode = [m[1], m[2]]
        elif champ == "titre":
            self.titre = None
            if self.rapport:
                if texte.startswith("Summary of the context and overall objectives"):
                    self.titre = "objectifs"
                elif texte.startswith("Work performed from the beginning"):
                    self.titre = "jalons"
            else:
                m = re.fullmatch(r"(.{1,100}) \(([1-9][0-9]{0,3})\)", texte)
                te.require(m and m[1] in _CATEGORIES, "Catégorie de livrable inconnue.")
                self.titre = _CATEGORIES[m[1]]
                te.require(self.titre not in self.groupes, "Catégorie en double.")
                self.groupes[self.titre] = [int(m[2]), 0]
        elif champ == "contenu" and self.titre and texte:
            te.require(self.titre not in self.mentions, "Contenu ambigu.")
            lexique = _THEMES if self.titre == "objectifs" else _TRAVAUX
            self.mentions[self.titre] = _mentions(texte, lexique)
            self.titre = None
        elif champ == "lien":
            te.require(self.titre in self.groupes and texte, "Livrable sans rubrique.")
            self.groupes[self.titre][1] += 1
            titre = texte.removesuffix("(opens in new window)").strip().lower()
            if titre in _TITRES:
                self.exemples.add(titre)

    def lire(self, url, corps):
        self.feed(corps.decode("utf-8-sig"))
        self.close()
        te.require(self.canoniques == [url] and self.fin and self.article_lu and not self.article
                   and not self.ignore and not self.capture, "Page incomplète ou autre convention.")
        statut = {"cloture": self.cloture or None}
        if self.rapport:
            te.require(self.periode and "jalons" in self.mentions, "Rapport incomplet.")
            return {**statut, "periode": self.periode, "objectifs": self.mentions.get("objectifs", []),
                    "jalons": self.mentions["jalons"]}
        te.require(self.groupes and all(n == vus for n, vus in self.groupes.values()),
                   "Nombre de livrables non confirmé.")
        return {**statut, "categories": {k: n for k, (n, _) in self.groupes.items()}, "exemples": sorted(self.exemples)}


def collecter(pid, *, lire_fiche=False):
    """Conserver séparément les données et la preuve de chaque lecture, y compris partielle."""
    te.require(type(lire_fiche) is bool, "Autorisation de lecture de fiche invalide.")
    te.require(type(pid) is str, "Identifiant CORDIS invalide.")
    te.identifier(pid)
    sources, limites = [], []
    for rubrique, label in (("reporting", "Rapport périodique"), ("results", "Catalogue des livrables")):
        url = f"https://cordis.europa.eu/project/id/{pid}/{rubrique}"
        source = dict(rubrique=rubrique, url=url, etat="non vérifié",
                      consultation_utc=None, sha256=None, cloture=None)
        sources.append(source)
        if not lire_fiche:
            limites.append(label + " non consulté")
            continue
        source.update(methode="GET", tentative_utc=maintenant().isoformat())
        try:
            corps = cordis_http.lire_suivi(pid, rubrique)
            source.update(consultation_utc=maintenant().isoformat(), sha256=sha256(corps).hexdigest())
            source.update(_Suivi(rubrique).lire(url, corps))
            source["etat"] = "lu"
        except (ValueError, OSError, AssertionError, OverflowError):
            limites.append(label + " inaccessible ou non vérifié")
    return {"sources": sources, "limites": limites}


def lignes(document, numeros):
    """Citer l'onglet via la fiche du projet, en conservant les URL complètes dans la preuve."""
    sortie = []
    cloture = False
    for source in document["sources"]:
        rapport = source["rubrique"] == "reporting"
        num = numeros.get(source["url"])
        if source["etat"] != "lu" or num not in (1, 2, 3):
            sortie.append("Rapport périodique non vérifié." if rapport else "Catalogue des livrables non vérifié.")
            continue
        if rapport:
            debut, fin = (date.fromisoformat(v).isoformat() for v in source["periode"])
            themes = ", ".join(_THEMES[v][1] for v in source["objectifs"][:2])
            jalons = ", ".join(_TRAVAUX[v][1] for v in source["jalons"][:2])
            objet = f"Thèmes des objectifs — {themes}." if themes else "Objectif à préciser."
            travaux = f"Travaux évoqués — {jalons}." if jalons else "Travaux à préciser."
            ligne = f"Rapport du {debut} au {fin}. {objet} {travaux}"
        else:
            n = sum(source["categories"].values())
            exemples = ", ".join(_TITRES[v] for v in source["exemples"][:3])
            docs = source["categories"].get("documents")
            ligne = f"Le catalogue des livrables affiche {n} entrée" + ("s" if n > 1 else "")
            if docs:
                ligne += f" dont {docs} dans la catégorie documents et rapports"
            ligne += "."
            if exemples:
                ligne += f" Exemples au catalogue — {exemples}."
        if source["cloture"] and not cloture:
            ligne += " La page indique la clôture du projet."
            cloture = True
        sortie.append(f"[{num}] {ligne}")
    sortie.append("Acceptation finale et impact non vérifiés.")
    return sortie
