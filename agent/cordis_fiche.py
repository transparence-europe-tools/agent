"""Lecture de la fiche CORDIS française. Aucun texte libre, lien ou nom dans la projection."""
from datetime import date
from hashlib import sha256
from html.parser import HTMLParser
import re

if __package__:
    from . import cordis_http
    from . import eurio
    from .te import identifier, require
    from .vigilance import empreinte
else:
    import cordis_http
    import eurio
    from te import identifier, require
    from vigilance import empreinte


def rcn(valeur):
    """Le numéro de référence CORDIS de l'organisme est distinct de son PIC."""
    return empreinte(valeur) if re.fullmatch(r"[0-9]{1,12}", valeur) else None


def _euros(texte):
    m = re.fullmatch(r"€ ?([0-9]{1,3}(?: [0-9]{3})*|[0-9]+),([0-9]{2})", texte)
    require(m and len(texte) <= 32, "Montant de la fiche ambigu.")
    return int(m[1].replace(" ", "")) * 100 + int(m[2])


class _Fiche(HTMLParser):
    """Ne lire que les montants visibles directement dans les blocs CORDIS attendus."""

    def __init__(self):
        super().__init__()
        self.canoniques = []
        self.budget = {}
        self.lignes = []
        self.section = None
        self.participants = None
        self.titre = None
        self.org = None
        self.divs = []
        self.attente = None
        self.ignore = None
        self.fin = False

    def handle_starttag(self, tag, attrs):
        if self.ignore:
            return
        require(not self.divs or self.divs[-1][0] != "net", "Montant net fragmenté.")
        if tag in ("script", "style", "template", "noscript", "iframe"):
            self.ignore = tag
            return
        a = dict(attrs)
        if tag == "link" and a.get("rel") == "canonical":
            self.canoniques.append(a.get("href"))
        if tag == "h3":
            self.titre = []
        if tag != "div":
            return
        classes = set((a.get("class") or "").split())
        champ = None
        if {"c-organisation", "c-part-info"} <= classes:
            require(self.org is None and self.section, "Organisme sans section.")
            enfant = "c-part-info__child" in classes
            require(not enfant or self.section == "participant", "Rôle de tiers ambigu.")
            self.org = {"fonction": "thirdParty" if enfant else self.section}
            champ = "organisme"
        elif self.org is not None:
            if "data-organizationrcn" in a:
                cle = rcn(a["data-organizationrcn"] or "")
                require(cle and "rcn_sha256" not in self.org and len(a) == len(attrs), "RCN ambigu.")
                self.org["rcn_sha256"] = cle
            if self.attente is not None:
                require(len(self.divs) == self.attente and "c-part-info__content" in classes,
                        "Emplacement du net inconnu.")
                self.attente = None
                champ = "net"
            elif "c-part-info__subtitle" in classes:
                champ = "libelle"
        elif "c-project-info__overall" in classes:
            champ = "totalCost"
        elif "c-project-info__eu" in classes:
            champ = "ecMaxContribution"
        self.divs.append((champ, []))

    def handle_data(self, data):
        if self.ignore:
            return
        if self.titre is not None:
            self.titre.append(data)
        if self.divs and self.divs[-1][0] in ("net", "libelle", "totalCost", "ecMaxContribution"):
            self.divs[-1][1].append(data)

    def handle_endtag(self, tag):
        if self.ignore:
            if self.ignore == tag:
                self.ignore = None
            return
        if tag == "html":
            self.fin = True
        if tag == "h3" and self.titre is not None:
            titre = " ".join("".join(self.titre).split())
            self.titre = None
            self.section = None
            if titre == "Coordinateur":
                self.section = "coordinator"
            elif m := re.fullmatch(r"Participants?(?: ?\(([0-9]{1,6})\))?", titre):
                self.section = "participant"
                if m[1] is not None:
                    require(self.participants is None, "Plusieurs listes de participants.")
                    self.participants = int(m[1])
        if tag != "div" or not self.divs:
            return
        champ, morceaux = self.divs.pop()
        texte = " ".join("".join(morceaux).split())
        if champ == "libelle" and texte.replace("’", "'") == "Contribution nette de l'UE":
            require("net" not in self.org, "Plusieurs nets par organisme.")
            self.attente = len(self.divs)
        elif champ == "net":
            self.org["net"] = _euros(texte)
        elif champ == "organisme":
            require(self.attente is None and "net" in self.org and "rcn_sha256" in self.org,
                    "Ligne de la fiche incomplète.")
            self.lignes.append(self.org)
            self.org = None
        elif champ in ("totalCost", "ecMaxContribution"):
            require(champ not in self.budget, "Budget ambigu.")
            self.budget[champ] = _euros(texte)


def extraire(pid, corps):
    page = _Fiche()
    page.feed(corps.decode("utf-8-sig"))
    page.close()
    require(page.canoniques == [f"https://cordis.europa.eu/project/id/{identifier(pid)}/fr"]
            and page.fin and not page.divs and page.org is None and not page.ignore and page.attente is None,
            "Fiche CORDIS incomplète ou projet différent.")
    # Le compteur de la fiche française inclut les tiers et exclut le coordinateur.
    if page.participants is not None:
        require(page.participants == len(page.lignes) - 1, "Liste des participants incomplète.")
    require(len(page.budget) == 2 and page.lignes and
            len({o["rcn_sha256"] for o in page.lignes}) == len(page.lignes),
            "Budget, organisme ou identifiant de fiche ambigu.")
    return {**page.budget, "organismes": page.lignes, "net_total": sum(o["net"] for o in page.lignes)}


_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
         "septembre", "octobre", "novembre", "décembre")
_DATES = {"project__info-signature": ("signature", "Date de signature de la CE"),
          "project__info-termination": ("resiliation", "Date de résiliation")}


def _date_fr(texte):
    m = re.fullmatch(r"([0-9]{1,2}) ([a-zéûô]{3,9}) ([0-9]{4})", texte.casefold())
    if m and m[2] in _MOIS:
        try:
            return date(int(m[3]), _MOIS.index(m[2]) + 1, int(m[1])).isoformat()
        except ValueError:
            pass
    return None


class _Calendrier(HTMLParser):
    """N'utiliser que le libellé et la date visibles dans leur bloc dédié."""

    def __init__(self):
        super().__init__()
        self.valeurs = {"signature": None, "resiliation": None}
        self.vus = set()
        self.ignore = self.cle = None

    def handle_starttag(self, tag, attrs):
        if self.ignore:
            return
        if tag in ("script", "style", "template", "noscript", "iframe"):
            self.ignore = tag
        a = dict(attrs)
        if self.cle:
            if tag == "span" and self.etape == 0 and "c-project-info__label" in (a.get("class") or "").split():
                self.etape = 1
            elif tag != "br" or self.etape != 0:
                self.etape = -1
        elif tag == "div" and a.get("data-se") in _DATES:
            self.cle, self.label = _DATES[a["data-se"]]
            self.etape = -1 if self.cle in self.vus else 0
            self.vus.add(self.cle)
            self.valeurs[self.cle] = None
            self.libelle, self.valeur = [], []
        if self.cle and (len(a) != len(attrs) or "hidden" in a or a.get("aria-hidden") == "true"):
            self.etape = -1

    def handle_data(self, data):
        if self.cle and not self.ignore:
            if self.etape == 1:
                self.libelle.append(data)
            elif self.etape == 2:
                self.valeur.append(data)
            elif data.strip():
                self.etape = -1

    def handle_endtag(self, tag):
        if self.ignore:
            if self.ignore == tag:
                self.ignore = None
        elif self.cle:
            if tag == "span" and self.etape == 1:
                self.etape = 2
            elif tag == "div":
                if self.etape == 2 and " ".join("".join(self.libelle).split()) == self.label:
                    self.valeurs[self.cle] = _date_fr(" ".join("".join(self.valeur).split()))
                self.cle = None
            elif tag != "br":
                self.etape = -1


def dates(corps):
    """Lire les dates de la convention sans confondre échéance, clôture et résiliation."""
    page = _Calendrier()
    page.feed(corps.decode("utf-8-sig"))
    page.close()
    return page.valeurs


def controler(pid, fiche, export, limites, *, calendrier=False):
    """Comparer les nets ligne à ligne même quand le total semble juste."""
    fiche.update(methode="GET", tentative_utc=eurio.maintenant().isoformat())
    try:
        corps = cordis_http.lire_fiche(pid)
        fiche.update(consultation_utc=eurio.maintenant().isoformat(), sha256=sha256(corps).hexdigest())
        fiche.update(extraire(pid, corps))
        if calendrier:
            fiche["calendrier"] = dates(corps)
    except (ValueError, OSError, AssertionError, OverflowError):
        limites.add("Fiche CORDIS indisponible, incomplète ou incohérente")
        return
    for champ in ("totalCost", "ecMaxContribution"):
        if fiche[champ] != export["project.csv"][champ]:
            limites.add(f"Fiche et ZIP en désaccord sur {champ}")
    if fiche["net_total"] != export["net_total"] or fiche["net_total"] != fiche["ecMaxContribution"]:
        limites.add("Somme des nets de la fiche à vérifier")
    locaux = export["organization.csv"]
    index = {o["rcn_sha256"]: o for o in locaux}
    if None in index or len(index) != len(locaux) or set(index) != {o["rcn_sha256"] for o in fiche["organismes"]}:
        limites.add("Les identifiants RCN du ZIP et de la fiche doivent correspondre un à un")
        return
    for ligne in fiche["organismes"]:
        local = index[ligne["rcn_sha256"]]
        ligne["ligne_zip"] = local["lignes"][0]
        net = local["netEcContribution"]
        ligne["ecart_avec_net"] = None if net is None else ligne["net"] - net
        if ligne["fonction"] != local["fonction"]:
            limites.add("Rôle différent entre fiche et ZIP")
        if ligne["ecart_avec_net"] != 0:
            limites.add("Contribution nette différente ou inconnue entre fiche et ZIP")
