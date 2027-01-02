"""Exports officiels à la demande. Aucune exploration de répertoire ni URL libre."""
import csv
import hashlib
import io
import os
import re
import tempfile
import zipfile
import zlib
from contextlib import closing
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

if __package__:
    from . import cordis_http
    from . import te
    from .garde import timestamp
    from .te import require
else:
    import cordis_http
    import te
    from garde import timestamp
    from te import require

JEU_HORIZON = "cordis-eu-research-projects-under-horizon-europe-2021-2027"
PAGE_HORIZON = "https://data.europa.eu/data/datasets/" + JEU_HORIZON
API_HORIZON = "https://data.europa.eu/api/hub/search/datasets/" + JEU_HORIZON
AIDE_ZIP = ("ZIP absent ou périmé. Ouvrir " + PAGE_HORIZON + " et télécharger manuellement "
            "cordis-HORIZONprojects-csv.zip. Joindre le fichier avec --cordis et préciser "
            "sa consultation avec --consulted-at, date et heure ISO avec fuseau.")
PAGE_FTS = "https://ec.europa.eu/budget/financial-transparency-system/help.html"
ZIP_MAX = 128 * 1024**2
CSV_MAX = 256 * 1024**2
DELAI = 600
FRAICHEUR = timedelta(hours=6)
_ETAG = r'(?:W/)?"[!#-~]{1,256}"'
_DATE_HTTP = r"[A-Za-z]{3}, [0-9]{2} [A-Za-z]{3} [0-9]{4} [0-9:]{8} GMT"
_ERREURS = (OSError, HTTPException, csv.Error, UnicodeError, zipfile.BadZipFile, zlib.error, EOFError,
            OverflowError, RuntimeError)


def _utc():
    return datetime.now(timezone.utc)


def _annee(annee):
    valeur = str(annee)
    require(re.fullmatch(r"20[0-9]{2}", valeur) and 2007 <= int(valeur) <= _utc().year,
            "Millésime FTS non autorisé.")
    return valeur


def catalogue_horizon():
    """Vérifier la notice et le lien de distribution, sans jamais suivre ce lien."""
    route = urlsplit(API_HORIZON)
    fin = monotonic() + cordis_http.DELAI
    try:
        with closing(HTTPSConnection(route.hostname, timeout=5)) as connexion:
            connexion.connect()
            canal = connexion.sock
            connexion.request("GET", route.path, headers={
                "Accept": "application/json", "Accept-Encoding": "identity",
                "User-Agent": "Transparence-Europe/1 (+https://github.com/transparence-europe-tools/agent)"})
            with connexion.getresponse() as reponse:
                require(reponse.headers.get_content_type() == "application/json", "Type de notice inconnu.")
                brut = cordis_http._corps(reponse, canal, fin, "application/json", 512 * 1024)
        consultation = _utc()
        document = te.lire_json(brut)
    except (OSError, HTTPException, ValueError):
        raise ValueError("Notice du catalogue européen indisponible ou incomplète.") from None
    resultat = document.get("result") if isinstance(document, dict) else None
    require(isinstance(resultat, dict) and resultat.get("id") == JEU_HORIZON,
            "Notice de jeu de données inattendue.")
    distributions = resultat.get("distributions")
    require(isinstance(distributions, list) and 0 < len(distributions) <= 128, "Distributions absentes ou ambiguës.")
    valides = 0
    for entree in distributions:
        require(isinstance(entree, dict), "Distribution invalide.")
        acces, liens = entree.get("access_url"), entree.get("download_url")
        if not any(isinstance(v, list) and te.CORDIS in v for v in (acces, liens)):
            continue
        format_jeu = entree.get("format")
        require(isinstance(format_jeu, dict) and format_jeu.get("id") == "CSV"
                and acces == liens == [te.CORDIS], "Distribution incohérente.")
        valides += 1
    require(valides == 1, "Distribution CSV des projets absente ou ambiguë.")
    # Aucune URL ou mention libre du JSON distant n’est transmise au moteur.
    return {"url": API_HORIZON, "page": PAGE_HORIZON, "distribution": te.CORDIS,
            "consultation_utc": consultation.isoformat(), "sha256": hashlib.sha256(brut).hexdigest()}


class _Catalogue(HTMLParser):
    """Lire les options du catalogue sans jamais en suivre les liens."""

    def __init__(self):
        super().__init__()
        self.liens = set()
        self.groupe = False

    def handle_starttag(self, tag, attrs):
        if tag == "optgroup":
            self.groupe = dict(attrs).get("label") == "FTS Data Sets"
        if tag == "option" and self.groupe:
            valeurs = [v for k, v in attrs if k == "value"]
            if len(valeurs) == 1:
                self.liens.add(valeurs[0])

    def handle_endtag(self, tag):
        if tag == "optgroup":
            self.groupe = False


def page_fts(annees=()):
    """Citer le catalogue effectivement consulté et vérifier les millésimes demandés."""
    attendus = {te.FTS.format(_annee(a)) for a in annees}
    route = urlsplit(PAGE_FTS)
    fin = monotonic() + cordis_http.DELAI
    try:
        with closing(HTTPSConnection(route.hostname, timeout=5)) as connexion:
            connexion.connect()
            canal = connexion.sock
            connexion.request("GET", route.path, headers={"Accept": "text/html", "Accept-Encoding": "identity"})
            with connexion.getresponse() as reponse:
                brut = cordis_http._corps(reponse, canal, fin, "text/html", 512 * 1024)
    except (OSError, HTTPException, ValueError):
        raise ValueError("Catalogue FTS indisponible ou incomplet.") from None
    consultation = _utc()
    catalogue = _Catalogue()
    try:
        catalogue.feed(brut.decode("utf-8"))
        catalogue.close()
    except (AssertionError, ValueError):
        raise ValueError("Format du catalogue FTS inattendu.") from None
    require(attendus <= catalogue.liens and any(te.FTS.format(a) in catalogue.liens
            for a in range(2007, consultation.year + 1)), "Export absent du catalogue officiel FTS.")
    return {"url": PAGE_FTS, "consultation_utc": consultation.isoformat(),
            "sha256": hashlib.sha256(brut).hexdigest()}


def _verifier(path, annee):
    if annee:
        with path.open(encoding="utf-8-sig", newline="") as f:
            colonnes = ("Year", "Project ID", "Reference (Budget)", *te.FIELDS)
            nombre = 0
            for _, ligne in te.rows(f, ",", colonnes):
                require(ligne["Year"].strip() == annee, "Millésime FTS incohérent.")
                nombre += 1
            require(nombre, "Export FTS vide.")
        return
    with zipfile.ZipFile(path) as z:
        membres = z.infolist()
        require(len(membres) <= 128 and sum(m.file_size for m in membres) <= 1024**3,
                "Archive CORDIS trop volumineuse.")
        for m in membres:
            require(not m.filename.startswith("/") and ".." not in m.filename.split("/")
                    and "\\" not in m.filename and not m.flag_bits & 1
                    and m.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                    "Membre du ZIP non admis.")
        require(z.testzip() is None, "Archive CORDIS corrompue.")
        for nom, colonnes in (("project.csv", ("id", "ecMaxContribution", "totalCost")),
                              ("organization.csv", ("projectID", "netEcContribution"))):
            noms = [m for m in membres if m.filename.split("/")[-1].lower() == nom]
            require(len(noms) == 1, "Table CORDIS absente ou ambiguë.")
            with z.open(noms[0]) as f, io.TextIOWrapper(f, encoding="utf-8-sig", newline="") as texte:
                champs = next(csv.reader(texte, delimiter=";", strict=True), [])
                require(len(set(champs)) == len(champs) and set(colonnes) <= set(champs) and texte.read(1),
                        "Colonnes ou données CORDIS manquantes.")


def _fichier(path, limite):
    require(not path.is_symlink() and path.is_file() and 0 < path.stat().st_size <= limite,
            "Fichier d’export absent, lié ou de taille invalide.")


def _lire(index, url, limite):
    require(not index.is_symlink(), "Lien de cache interdit.")
    if not index.exists():
        return None
    _fichier(index, 4096)
    doc = te.load(index)
    require(isinstance(doc, dict) and doc.get("url") == url
            and isinstance(doc.get("sha256"), str) and re.fullmatch("[a-f0-9]{64}", doc["sha256"])
            and set(doc) <= {"url", "sha256", "consultation_utc", "etag", "modification"},
            "Index d’export non conforme.")
    path = index.parent / (doc["sha256"] + Path(url).suffix)
    _fichier(path, limite)
    require(te.digest(path) == doc["sha256"], "Empreinte du cache non conforme.")
    return dict(doc, path=path, origine="cache")


def _copier(lire, cible, taille, limite, canal=None, fin=None):
    require(0 < taille <= limite, "Taille d’export hors limite.")
    empreinte = hashlib.sha256()
    fd = os.open(cible, os.O_EXCL | os.O_CREAT | os.O_WRONLY | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(fd, "wb") as fichier:
        while taille:
            if canal is not None:
                restant = fin - monotonic()
                require(restant > 0, "Délai de téléchargement dépassé.")
                canal.settimeout(min(30, restant))
            bloc = lire(min(65536, taille))
            require(bloc and len(bloc) <= taille, "Export interrompu.")
            taille -= len(bloc)
            empreinte.update(bloc)
            fichier.write(bloc)
    require(fin is None or monotonic() < fin, "Délai de téléchargement dépassé.")
    return empreinte.hexdigest()


def _get_fts(annee, cible, ancien):
    # Seuls les CSV financiers ont un transport. Le ZIP reste un import local.
    url = te.FTS.format(_annee(annee))
    route = urlsplit(url)
    accept = "text/csv"
    entetes = {"Accept": accept, "Accept-Encoding": "identity"}
    if ancien:
        for cle, champ, motif in (("etag", "If-None-Match", _ETAG),
                                  ("modification", "If-Modified-Since", _DATE_HTTP)):
            if cle in ancien:
                require(isinstance(ancien[cle], str) and re.fullmatch(motif, ancien[cle]),
                        "Validateur HTTP en cache invalide.")
                entetes[champ] = ancien[cle]
    fin = monotonic() + DELAI
    with closing(HTTPSConnection(route.hostname, timeout=8)) as connexion:
        connexion.connect()
        canal = connexion.sock
        connexion.request("GET", route.path, headers=entetes)
        with connexion.getresponse() as reponse:
            h = reponse.headers
            if reponse.status == 304:
                require(("If-None-Match" in entetes or "If-Modified-Since" in entetes)
                        and "Content-Range" not in h and monotonic() < fin
                        and all(cle not in ancien or champ not in h or h.get_all(champ) == [ancien[cle]]
                                for cle, champ in (("etag", "ETag"), ("modification", "Last-Modified"))),
                        "Réponse conditionnelle sans preuve.")
                return None
            longueur = reponse.getheader("Content-Length", "")
            require(reponse.status == 200 and len(h.get_all("Content-Type", [])) == 1
                    and h.get_content_type() == accept and "Content-Range" not in h
                    and "Transfer-Encoding" not in h and re.fullmatch("[0-9]{1,12}", longueur)
                    and reponse.getheader("Content-Encoding", "identity").lower() == "identity",
                    "Export UE inattendu ou partiel. Aucune redirection suivie.")
            sha = _copier(reponse.read1, cible, int(longueur), CSV_MAX, canal, fin)
            meta = {"url": url, "sha256": sha, "consultation_utc": _utc().isoformat()}
            for cle, champ, motif in (("etag", "ETag", _ETAG), ("modification", "Last-Modified", _DATE_HTTP)):
                valeur = reponse.getheader(champ, "")
                if re.fullmatch(motif, valeur):
                    meta[cle] = valeur
            return meta


def _sortie(meta):
    return {cle: meta[cle] for cle in ("path", "url", "sha256", "consultation_utc", "origine")}


def _obtenir(cache, annee=None, source=None, revalider=False):
    url = te.FTS.format(annee) if annee else te.CORDIS
    limite = CSV_MAX if annee else ZIP_MAX
    cache = Path(cache)
    try:
        require(not cache.is_symlink() and not cache.parent.is_symlink(), "Lien de cache interdit.")
        cache.mkdir(mode=0o700, exist_ok=True)
        index = cache / (url.rsplit("/", 1)[1] + ".json")
        ancien = _lire(index, url, limite)
        if ancien:
            instant = timestamp(ancien.get("consultation_utc"))
            maintenant = _utc()
            require(instant <= maintenant, "Cache daté du futur.")
            if (not source and not revalider and instant.date() == maintenant.date()
                    and maintenant - instant < FRAICHEUR):
                if annee is None:
                    _verifier(ancien["path"], None)
                return _sortie(ancien)
        require(annee is not None or source is not None, AIDE_ZIP)
        with tempfile.TemporaryDirectory(dir=cache) as temporaire:
            cible = Path(temporaire) / "transfert"
            if source:
                path, heure, sha = source
                consultation = timestamp(heure)
                require(consultation <= _utc() and (not ancien or consultation >= instant),
                        "Consultation future ou antérieure au cache.")
                _fichier(path, limite)
                with path.open("rb") as f:
                    calcul = _copier(f.read, cible, os.fstat(f.fileno()).st_size, limite)
                    require(not f.read(1) and calcul == sha, "Empreinte de l’export fourni non conforme.")
                meta = {"url": url, "sha256": calcul, "consultation_utc": consultation.isoformat()}
            else:
                meta = _get_fts(annee, cible, ancien)
                if meta is None:
                    # Une vraie réponse HTTP 304 est une nouvelle consultation.
                    ancien.update(origine="revalide", consultation_utc=_utc().isoformat())
                    te.dump(index, {k: v for k, v in ancien.items() if k not in ("path", "origine")})
                    return _sortie(ancien)
            _verifier(cible, annee)
            archive = cache / (meta["sha256"] + Path(url).suffix)
            try:
                os.link(cible, archive)  # Exclusif, aucun fichier existant n’est écrasé.
            except FileExistsError:
                _fichier(archive, limite)
                require(te.digest(archive) == meta["sha256"], "Collision de cache.")
            te.dump(index, meta)
            return _sortie(dict(meta, path=archive, origine="import" if source else "direct"))
    except _ERREURS:
        raise ValueError("Export UE illisible ou indisponible. Vérifier la source ou fournir le fichier.") from None


def cordis(cache, *, archive_locale=None, consultation=None, empreinte=None, revalider=False):
    """Cache local récent ou import manuel. Aucune requête au serveur de fichiers."""
    if archive_locale is None:
        require(consultation is None and empreinte is None, AIDE_ZIP)
        return _obtenir(cache, revalider=revalider)
    require(isinstance(archive_locale, (str, Path)) and isinstance(consultation, str), AIDE_ZIP)
    chemin = Path(archive_locale)
    _fichier(chemin, ZIP_MAX)
    try:
        timestamp(consultation)
    except (ValueError, OverflowError):
        raise ValueError("Date de consultation du ZIP invalide. Utiliser le format ISO avec fuseau.") from None
    if empreinte is None:
        avant = te.source_etat(chemin)
        empreinte = te.digest(chemin)
        te.source_stable(chemin, avant)
    require(isinstance(empreinte, str) and re.fullmatch("[a-fA-F0-9]{64}", empreinte),
            "Empreinte locale attendue en SHA-256.")
    return importer(cache, chemin, te.CORDIS, consultation, empreinte.lower())


def fts(cache, annee, *, revalider=False):
    return _obtenir(cache, _annee(annee), revalider=revalider)


def importer(cache, chemin, url, consultation_utc, sha256):
    """Amorçage explicite depuis un relevé local, sans fabriquer de date de consultation."""
    require(isinstance(url, str), "URL d’export inconnue.")
    annee = None
    if url != te.CORDIS:
        annee = _annee(url.rsplit("/", 1)[-1][:4])
        require(url == te.FTS.format(annee), "URL d’export inconnue.")
    return _obtenir(cache, annee, (Path(chemin), consultation_utc, sha256))
