"""Transport CORDIS simulé entièrement en mémoire, avec le vrai lecteur HTTP."""
from http.client import BadStatusLine, HTTPResponse
from io import BytesIO
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
import cordis_http as http
import eurio

REQUETE = eurio.requete("999999900", "projet")
MIME = "application/sparql-results+json"


def reponse(corps=b"{}", entetes="", statut=200, mime=MIME):
    debut = f"HTTP/1.1 {statut} Test\r\nContent-Type: {mime}\r\n{entetes}\r\n"
    canal = SimpleNamespace(makefile=lambda mode: BytesIO(debut.encode("ascii") + corps))
    r = HTTPResponse(canal)
    r.begin()
    return r


class Transport(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("socket.socket", side_effect=AssertionError("Réseau interdit")))
        self.https = self.enterContext(patch.object(http, "HTTPSConnection"))
        self.client = self.https.return_value

    def test_fiche_get_unique_sans_cookie_ni_parametre(self):
        corps = "<html>Essai de vérification</html>".encode()
        for pid, mime in (("12345", "text/html"), ("999999900", "text/html; charset=utf-8"),
                          ("123456789012", 'text/html; Charset="UTF-8"')):
            with self.subTest(pid=pid):
                self.https.reset_mock()
                self.client.getresponse.return_value = reponse(corps, mime=mime)
                self.assertEqual(http.lire_fiche(pid), corps)
                self.https.assert_called_once_with("cordis.europa.eu", timeout=5)
                self.client.request.assert_called_once_with(
                    "GET", f"/project/id/{pid}/fr", headers={"Accept": "text/html", "Accept-Encoding": "identity"})
                self.client.close.assert_called_once()

    def test_fiche_refus_avant_connexion(self):
        for pid in (None, 12345, "1234", "1234567890123", "１２３４５", "12345\n",
                    "12345/fr", "../12345", "12345?format=json", "12345%2Ffr", "+12345"):
            with self.subTest(pid=pid), self.assertRaises(ValueError):
                http.lire_fiche(pid)
        self.https.assert_not_called()

    def test_fiche_non_conforme_rejetee_sans_redirection(self):
        for r in (reponse(statut=302, entetes="Location: https://externe.invalid/\r\n", mime="text/html"),
                  reponse(mime=MIME), reponse(mime="text/html; charset=ISO-8859-1"),
                  reponse(mime="text/html; charset=UTF-8; charset=ASCII"),
                  reponse(b"\xff", mime="text/html"), reponse(mime="text/html", entetes="Content-Type: text/html\r\n")):
            self.client.reset_mock()
            self.client.getresponse.return_value = r
            with self.assertRaises(ValueError) as erreur:
                http.lire_fiche("12345")
            self.assertNotIsInstance(erreur.exception, http.Indisponible)
            self.client.request.assert_called_once()
            self.assertTrue(r.closed)

    def test_fiche_limite_specifique_et_troncature(self):
        self.assertEqual(http.TAILLE_FICHE_MAX, 2_500_000)
        self.assertEqual(http.TAILLE_MAX, 512 * 1024)
        with patch.object(http, "TAILLE_FICHE_MAX", 2):
            for r in (reponse(b"abc", mime="text/html"),
                      reponse(b"a", mime="text/html", entetes="Content-Length: 2\r\n"),
                      reponse(mime="text/html", entetes="Content-Length: 3\r\n")):
                self.client.getresponse.return_value = r
                with self.assertRaises(http.Indisponible):
                    http.lire_fiche("12345")
            self.client.getresponse.return_value = reponse(b"ab", mime="text/html")
            self.assertEqual(http.lire_fiche("12345"), b"ab")

    def test_indisponibilite_distinguee_des_anomalies_de_protocole(self):
        for r in (reponse(statut=206), reponse(statut=429), reponse(statut=503),
                  reponse(entetes="X-SQL-State: S1TAT\r\n"),
                  reponse(entetes="X-SPARQL-Partial-Results: 1\r\n"),
                  reponse(entetes="Content-Length: 3000000\r\n"),
                  reponse(entetes="Content-Length: 100\r\n"),
                  reponse(b"2\r\n{}", "Transfer-Encoding: chunked\r\n")):
            self.client.getresponse.return_value = r
            with self.assertRaises(http.Indisponible):
                http.lire(REQUETE)
        for r in (reponse(statut=307), reponse(statut=401), reponse(mime="text/html"),
                  reponse(entetes="X-SQL-State: S1TAT\r\nX-SQL-State: 00000\r\n"),
                  reponse(entetes="Content-Encoding: gzip\r\n"),
                  reponse(entetes="Content-Length: 2\r\nContent-Length: 2\r\n")):
            self.client.getresponse.return_value = r
            with self.assertRaises(ValueError) as erreur:
                http.lire(REQUETE)
            self.assertNotIsInstance(erreur.exception, http.Indisponible)
        self.client.getresponse.side_effect = TimeoutError("texte externe")
        with self.assertRaises(http.Indisponible):
            http.lire_fiche("12345")
        self.client.getresponse.side_effect = http.SSLCertVerificationError("texte externe")
        with self.assertRaises(ValueError) as erreur:
            http.lire(REQUETE)
        self.assertNotIsInstance(erreur.exception, http.Indisponible)

    def test_hote_ferme_parametre_unique_sans_cle_ni_cookie(self):
        self.client.getresponse.return_value = reponse(mime=MIME + "; charset=UTF-8")
        self.assertEqual(http.lire(REQUETE), b"{}")
        self.https.assert_called_once_with("cordis.europa.eu", timeout=5)
        self.client.request.assert_called_once()
        args, kwargs = self.client.request.call_args
        methode, url = args
        self.assertEqual(methode, "GET")
        self.assertEqual(urlsplit(url).path, "/datalab/sparql-api")
        self.assertEqual(parse_qs(urlsplit(url).query), {"query": [REQUETE]})
        self.assertEqual(kwargs, {"headers": {"Accept": MIME, "Accept-Encoding": "identity"}})
        self.client.close.assert_called_once()

    def test_lecture_seule_bornee(self):
        for q in ("DELETE WHERE { ?s ?p ?o } LIMIT 2", "SELECT * WHERE { ?s ?p ?o }",
                  "SELECT * WHERE { SERVICE <https://exemple.invalid> {} } LIMIT 2"):
            with self.assertRaises(ValueError):
                http.lire(q)
        self.https.assert_not_called()

    def test_transport_ferme_aux_requetes_libres_et_a_la_collecte_du_site(self):
        for q in (None, 42, "SELECT * WHERE { ?s ?p ?o } LIMIT 1",
                  REQUETE.replace("LIMIT 8", "LIMIT 9"), REQUETE + "# commentaire",
                  REQUETE.replace("999999900", '999999900" "999999901'),
                  REQUETE.replace("e:title", "e:legalName")):
            with self.subTest(q=q), self.assertRaises(ValueError):
                http.lire(q)
        for chemin in ("/data/fichier.zip", "/search", "/project/id/12345/fr?format=pdf",
                       "/project/id/12345/persons", "/project/id/12345/../../data/"):
            with self.subTest(chemin=chemin), self.assertRaises(ValueError):
                http._get(chemin, "text/html", 1024)
        self.https.assert_not_called()
        self.client.getresponse.return_value = reponse()
        self.assertEqual(http.lire(eurio.requete("999999900", "roles")), b"{}")

    def test_aucune_redirection_ni_relance(self):
        for statut in (206, 301, 302, 307, 401, 429, 500):
            self.client.reset_mock()
            self.client.getresponse.return_value = reponse(
                statut=statut, entetes="Location: https://externe.invalid/\r\n")
            with self.subTest(statut=statut), self.assertRaises(ValueError):
                http.lire(REQUETE)
            self.client.request.assert_called_once()
            self.client.close.assert_called_once()

    def test_refus_des_reponses_inexploitables_meme_en_http_200(self):
        for r in (reponse(b""), reponse(mime="text/html"),
                  reponse(entetes="Content-Type: text/html\r\n"),
                  reponse(entetes="X-SQL-State: S1TAT\r\n"),
                  reponse(entetes="X-SQL-State: 00000\r\nX-SQL-State: S1TAT\r\n"),
                  reponse(entetes="X-SQL-Message: test\r\n"),
                  reponse(entetes="X-SPARQL-MaxRows: 1\r\n"),
                  reponse(entetes="Content-Range: bytes 0-1/500\r\n"),
                  reponse(entetes="Content-Length: 100\r\n"),
                  reponse(entetes="Content-Encoding: gzip\r\n"),
                  reponse(entetes="Content-Length: 2\r\nTransfer-Encoding: chunked\r\n"),
                  reponse(entetes="Content-Length: 2\r\nContent-Length: 2\r\n"),
                  reponse(b"2\r\n{}", "Transfer-Encoding: chunked\r\n")):
            self.client.getresponse.return_value = r
            with self.assertRaises(ValueError):
                http.lire(REQUETE)
            self.assertTrue(r.closed)

    def test_taille_limitee_meme_sans_taille_annoncee(self):
        with patch.object(http, "TAILLE_MAX", 2):
            for r in (reponse(b"{} "), reponse(entetes="Content-Length: 3\r\n"),
                      reponse(b"3\r\n{} \r\n0\r\n\r\n", "Transfer-Encoding: chunked\r\n")):
                self.client.getresponse.return_value = r
                with self.assertRaises(ValueError):
                    http.lire(REQUETE)
            for r in (reponse(mime="application/json"), reponse(entetes="Content-Length: 2\r\n"),
                      reponse(b"2\r\n{}\r\n0\r\n\r\n", "Transfer-Encoding: chunked\r\n")):
                self.client.getresponse.return_value = r
                self.assertEqual(http.lire(REQUETE), b"{}")

    def test_expiration_pendant_lecture(self):
        self.client.getresponse.return_value = reponse()
        with patch.object(http, "monotonic", side_effect=[0, 1, 2, 19]), self.assertRaises(ValueError):
            http.lire(REQUETE)
        self.client.close.assert_called_once()

    def test_aucun_texte_distant_dans_les_erreurs(self):
        for exc in (OSError("texte externe"), TimeoutError("texte externe"), BadStatusLine("texte externe")):
            self.client.getresponse.side_effect = exc
            with self.assertRaises(ValueError) as erreur:
                http.lire(REQUETE)
            self.assertNotIn("texte externe", str(erreur.exception))
