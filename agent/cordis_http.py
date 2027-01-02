"""Lectures HTTPS de CORDIS, sans proxy, redirection ni relance."""
from http.client import HTTPException, HTTPSConnection, IncompleteRead
import re
from ssl import SSLCertVerificationError
from time import monotonic
from urllib.parse import urlencode

_HOTE = "cordis.europa.eu"
_CHEMIN = "/datalab/sparql-api"
ENDPOINT = "https://" + _HOTE + _CHEMIN
TAILLE_MAX = 512 * 1024
TAILLE_FICHE_MAX = 2_500_000
DELAI = 18
_MIME = "application/sparql-results+json"
_HTML = "text/html"


class Indisponible(ValueError):
    """Transport interrompu ou lecture incomplète. Ne jamais exploiter les octets reçus."""


def _limiter(canal, fin):
    restant = fin - monotonic()
    if restant <= 0:
        raise TimeoutError
    canal.settimeout(restant)


def _corps(reponse, canal, fin, accepte, limite):
    # Virtuoso peut signaler une réponse partielle même avec HTTP 200.
    h = reponse.headers
    types = (_HTML,) if accepte == _HTML else (_MIME, "application/json")
    if reponse.status in (206, 408, 429) or 500 <= reponse.status < 600:
        raise Indisponible("Service CORDIS indisponible ou réponse partielle.")
    if (reponse.status != 200 or len(h.get_all("Content-Type", [])) != 1
            or h.get_content_type() not in types):
        raise ValueError("Réponse CORDIS inattendue.")
    if accepte == _HTML:
        encodages = [v for k, v in h.get_params() if k.lower() == "charset"]
        if encodages and (len(encodages) != 1 or str(encodages[0]).lower() != "utf-8"):
            raise ValueError("Encodage de fiche CORDIS non admis.")
    taille = reponse.getheader("Content-Length")
    transfert = reponse.getheader("Transfer-Encoding", "").lower()
    if (reponse.getheader("Content-Encoding", "identity").lower() != "identity"
            or transfert not in ("", "chunked")
            or (taille is not None and (transfert or not re.fullmatch(r"[0-9]{1,18}", taille)))):
        raise ValueError("Encodage ou taille de réponse CORDIS non admis.")
    etat = reponse.getheader("X-SQL-State", "00000")
    if etat not in ("00000", "S1TAT"):
        raise ValueError("État SQL CORDIS invalide.")
    if (any(k in h for k in ("Content-Range", "X-SPARQL-MaxRows", "X-SPARQL-Partial-Results"))
            or etat == "S1TAT"):
        raise Indisponible("Résultats CORDIS potentiellement incomplets.")
    if "X-SQL-Message" in h:
        raise ValueError("Erreur de requête CORDIS.")
    if taille is not None and int(taille) > limite:
        raise Indisponible("Réponse CORDIS trop volumineuse.")

    corps = bytearray()
    while not reponse.isclosed():
        _limiter(canal, fin)
        bloc = reponse.read1(min(65536, limite + 1 - len(corps)))
        if not bloc:
            break
        corps.extend(bloc)
        if len(corps) > limite:
            raise Indisponible("Réponse CORDIS trop volumineuse.")
    if monotonic() >= fin or not corps or (taille is not None and len(corps) != int(taille)):
        raise Indisponible("Réponse CORDIS incomplète ou hors délai.")
    if accepte == _HTML:
        corps.decode("utf-8")
    return bytes(corps)


def _get(cible, accepte, limite):
    if not ((accepte == _HTML and re.fullmatch(r"/project/id/[0-9]{5,12}/(?:fr|reporting|results)", cible))
            or (accepte == _MIME and cible.startswith(_CHEMIN + "?query="))):
        raise ValueError("Chemin CORDIS interdit.")
    fin = monotonic() + DELAI
    try:
        connexion = HTTPSConnection(_HOTE, timeout=5)
        try:
            connexion.connect()
            canal = connexion.sock
            _limiter(canal, fin)
            connexion.request("GET", cible, headers={"Accept": accepte, "Accept-Encoding": "identity"})
            with connexion.getresponse() as reponse:
                return _corps(reponse, canal, fin, accepte, limite)
        finally:
            connexion.close()
    except (SSLCertVerificationError, UnicodeError):
        raise ValueError("Certificat ou encodage CORDIS invalide.") from None
    except (OSError, IncompleteRead):
        raise Indisponible("Lecture CORDIS indisponible ou hors délai.") from None
    except HTTPException:
        raise ValueError("Réponse HTTP CORDIS invalide.") from None


def lire(requete: str) -> bytes:
    """Le transport refuse les requêtes libres, y compris les SELECT avec LIMIT."""
    if __package__:
        from . import eurio
    else:
        import eurio
    if not eurio.autorisee(requete):
        raise ValueError("Lecture CORDIS non autorisée.")
    return _get(_CHEMIN + "?" + urlencode({"query": requete}), _MIME, TAILLE_MAX)


def lire_fiche(pid: str) -> bytes:
    """Lire uniquement la fiche française d'un projet identifié par son numéro."""
    if type(pid) is not str or not re.fullmatch(r"[0-9]{5,12}", pid):
        raise ValueError("Identifiant CORDIS invalide.")
    return _get(f"/project/id/{pid}/fr", _HTML, TAILLE_FICHE_MAX)


def lire_suivi(pid: str, rubrique: str) -> bytes:
    """Seules les deux pages officielles du projet sont admises."""
    if (type(pid) is not str or not re.fullmatch(r"[0-9]{5,12}", pid)
            or type(rubrique) is not str or rubrique not in ("reporting", "results")):
        raise ValueError("Projet ou rubrique CORDIS invalide.")
    return _get(f"/project/id/{pid}/{rubrique}", _HTML, TAILLE_FICHE_MAX)
