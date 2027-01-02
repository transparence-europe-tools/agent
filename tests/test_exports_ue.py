"""Archives inventées et réponses HTTP simulées, sans aucun accès réseau."""
from datetime import datetime, timedelta, timezone
import hashlib
from http.client import HTTPResponse
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
import exports_ue as ue
import te

DATE = datetime(2026, 2, 5, 14, tzinfo=timezone.utc)
CSV = (",".join(["Year", "Project ID", "Reference (Budget)", *te.FIELDS]) +
       "\n2024,999999999,TEST.1,123,0,123,12\n").encode()
VALIDATEURS = 'ETag: "exemple"\r\nLast-Modified: Wed, 04 Feb 2026 11:12:13 GMT\r\n'


def archive(autre=""):
    flux = BytesIO()
    with ZipFile(flux, "w") as z:
        z.writestr("project.csv", 'id;ecMaxContribution;totalCost\n999999999;123;222\n')
        z.writestr("organization.csv", '"projectID";"netEcContribution"\n999999999;123\n')
        if autre:
            z.writestr(autre, "essai")
    return flux.getvalue()


def reponse(corps=CSV, statut=200, mime="text/csv", supplement="", longueur=None):
    taille = len(corps) if longueur is None else longueur
    entetes = (f"HTTP/1.1 {statut} Test\r\nContent-Type: {mime}\r\n"
               f"Content-Length: {taille}\r\n{supplement}\r\n").encode("ascii")
    r = HTTPResponse(SimpleNamespace(makefile=lambda _: BytesIO(entetes + corps)))
    r.begin()
    return r


class Exports(unittest.TestCase):
    def setUp(self):
        self.racine = Path(self.enterContext(TemporaryDirectory()))
        self.cache = self.racine / "exports"
        self.url = te.FTS.format("2024")
        self.fichier = self.racine / "exemple.csv"
        self.fichier.write_bytes(CSV)
        self.sha = hashlib.sha256(CSV).hexdigest()
        self.enterContext(patch("socket.socket", side_effect=AssertionError("Accès réseau interdit")))
        self.https = self.enterContext(patch.object(ue, "HTTPSConnection"))
        self.client = self.https.return_value
        self.horloge = self.enterContext(patch.object(ue, "_utc", return_value=DATE))

    def test_cache_du_jour_verifie_sans_nouvelle_consultation(self):
        self.client.getresponse.return_value = reponse(supplement=VALIDATEURS)
        direct = ue.fts(self.cache, 2024)
        self.horloge.return_value += timedelta(hours=5, minutes=59)
        copie = ue.fts(self.cache, "2024")
        self.assertEqual(copie["origine"], "cache")
        self.assertEqual(direct["origine"], "direct")
        self.assertEqual(copie["path"].read_bytes(), CSV)
        self.assertEqual(copie["consultation_utc"], DATE.isoformat())
        self.assertEqual(copie["sha256"], self.sha)
        self.assertEqual(copie["url"], self.url)
        self.https.assert_called_once_with("ec.europa.eu", timeout=8)
        self.client.request.assert_called_once_with(
            "GET", "/budget/financial-transparency-system/download/2024_FTS_dataset_en.csv",
            headers={"Accept": "text/csv", "Accept-Encoding": "identity"})
        self.client.close.assert_called_once()
        copie["path"].write_bytes(b"modification")
        with self.assertRaises(ValueError):
            ue.fts(self.cache, 2024)
        self.client.request.assert_called_once()

    def test_cache_expire_revalidation_conditionnelle_ou_nouvelle_version(self):
        self.client.getresponse.side_effect = [
            reponse(supplement=VALIDATEURS), reponse(b"", 304), reponse(CSV.replace(b"123", b"444"))]
        initial = ue.fts(self.cache, 2024)
        self.horloge.return_value += timedelta(hours=6)
        resultat = ue.fts(self.cache, 2024)
        self.assertEqual(resultat["origine"], "revalide")
        self.assertEqual(resultat["consultation_utc"], self.horloge.return_value.isoformat())
        entetes = self.client.request.call_args.kwargs["headers"]
        self.assertEqual(entetes["If-None-Match"], '"exemple"')
        self.assertEqual(entetes["If-Modified-Since"], "Wed, 04 Feb 2026 11:12:13 GMT")
        self.horloge.return_value += timedelta(hours=4, minutes=30)
        autre = ue.fts(self.cache, 2024)
        self.assertNotEqual(autre["sha256"], initial["sha256"])
        self.assertEqual(initial["path"].read_bytes(), CSV)
        self.assertEqual(autre["path"].read_bytes(), CSV.replace(b"123", b"444"))

    def test_cache_expire_non_recycle_sur_erreur_ou_changement_de_validateur(self):
        self.client.getresponse.side_effect = [
            reponse(supplement=VALIDATEURS), reponse(b"", 304, supplement='ETag: "autre"\r\n'),
            reponse(b"", 500), reponse(b"tronque", longueur=200), TimeoutError("texte externe")]
        initial = ue.fts(self.cache, 2024)
        self.horloge.return_value += timedelta(hours=6)
        for _ in range(4):
            with self.assertRaises(ValueError) as erreur:
                ue.fts(self.cache, 2024)
            self.assertNotIn("texte externe", str(erreur.exception))
            self.assertEqual(initial["path"].read_bytes(), CSV)
            self.assertEqual(len(list(self.cache.iterdir())), 2)

    def test_import_date_empreinte_et_adresse_exactes(self):
        instant = DATE.isoformat()
        for url, date, sha in ((self.url + "?foo", instant, self.sha),
                               (self.url.replace("ec.", "autre."), instant, self.sha),
                               (self.url, "2026-02-05", self.sha),
                               (self.url, (DATE + timedelta(seconds=1)).isoformat(), self.sha),
                               (self.url, instant, "f" * 64)):
            with self.assertRaises(ValueError):
                ue.importer(self.cache, self.fichier, url, date, sha)
        doc = ue.importer(self.cache, self.fichier, self.url, instant, self.sha)
        self.assertEqual(doc["origine"], "import")
        self.assertNotEqual(doc["path"], self.fichier)
        self.assertEqual(ue.fts(self.cache, 2024)["path"], doc["path"])
        self.https.assert_not_called()

    def test_millesimes_et_csv_non_conformes(self):
        for valeur in (None, True, 2006, 2027, "２０２４", "2024\n", "../2024", "2024#"):
            with self.subTest(valeur=valeur), self.assertRaises(ValueError):
                ue.fts(self.cache, valeur)
        self.https.assert_not_called()
        for corps in (b"", b"<!DOCTYPE html>", CSV.replace(b"2024", b"2022"),
                      CSV.replace(b"Project ID", b"Year"), CSV + b"2024,b\n", CSV + b"\xff",
                      CSV.splitlines()[0], CSV + b'"'):
            self.client.getresponse.return_value = reponse(corps)
            with self.assertRaises(ValueError):
                ue.fts(self.cache, 2024)
            self.assertEqual(list(self.cache.iterdir()), [])

    def test_zip_source_unique_et_controle_integrite(self):
        z = archive()
        self.client.getresponse.return_value = reponse(z, mime="application/zip")
        doc = ue.cordis(self.cache)
        self.assertEqual(doc["path"].read_bytes(), z)
        self.assertEqual(doc["url"], te.CORDIS)
        self.https.assert_called_once_with("cordis.europa.eu", timeout=8)
        self.client.request.assert_called_once_with(
            "GET", "/data/cordis-HORIZONprojects-csv.zip",
            headers={"Accept": "application/zip", "Accept-Encoding": "identity"})

    def test_zip_tronque_ambigu_corrompu_ou_chemin_interdit(self):
        z = archive()
        for corps in (z[:-10], z.replace(b"123", b"555"), archive("../test"),
                      archive("sub/project.csv"), b"<!DOCTYPE html>"):
            self.client.getresponse.return_value = reponse(corps, mime="application/zip")
            with self.assertRaises(ValueError):
                ue.cordis(self.cache)
            self.assertEqual(list(self.cache.iterdir()), [])

    def test_reponses_ambigues_redirection_taille_et_delai(self):
        for r in (reponse(statut=301, supplement="Location: https://hors.invalid/\r\n"),
                  reponse(statut=304), reponse(statut=206), reponse(mime="text/html"),
                  reponse(longueur=ue.CSV_MAX + 1), reponse(longueur=len(CSV) + 2),
                  reponse(supplement="Content-Type: text/csv\r\n"),
                  reponse(supplement="Content-Length: 12\r\n"),
                  reponse(supplement="Transfer-Encoding: chunked\r\n"),
                  reponse(supplement="Content-Range: bytes 0-2/3\r\n"),
                  reponse(supplement="Content-Encoding: gzip\r\n")):
            self.client.reset_mock()
            self.client.getresponse.return_value = r
            with self.assertRaises(ValueError):
                ue.fts(self.cache, 2024)
            self.client.request.assert_called_once()
            self.assertTrue(r.closed)
            self.assertEqual(list(self.cache.iterdir()), [])
        self.client.getresponse.return_value = reponse()
        with patch.object(ue, "monotonic", side_effect=[1, 1, ue.DELAI + 2]), self.assertRaises(ValueError):
            ue.fts(self.cache, 2024)
        self.assertEqual(list(self.cache.iterdir()), [])

    def test_liens_vers_fichier_dossier_index_ou_archive_interdits(self):
        self.cache.mkdir()
        lien = self.racine / "lien"
        lien.symlink_to(self.cache, target_is_directory=True)
        with self.assertRaises(ValueError):
            ue.fts(lien, 2024)
        lien.unlink()
        lien.symlink_to(self.fichier)
        with self.assertRaises(ValueError):
            ue.importer(self.cache, lien, self.url, DATE.isoformat(), self.sha)
        index = self.cache / "2024_FTS_dataset_en.csv.json"
        index.symlink_to(self.fichier)
        with self.assertRaises(ValueError):
            ue.fts(self.cache, 2024)
        self.https.assert_not_called()
        index.unlink()
        (self.cache / (self.sha + ".csv")).symlink_to(self.fichier)
        self.client.getresponse.return_value = reponse()
        with self.assertRaises(ValueError):
            ue.fts(self.cache, 2024)
        self.assertEqual(self.fichier.read_bytes(), CSV)

    def test_cache_ne_peut_fournir_une_adresse_ni_un_entete_arbitraires(self):
        self.client.getresponse.return_value = reponse(supplement=VALIDATEURS)
        ue.fts(self.cache, 2024)
        self.horloge.return_value += timedelta(days=1)
        index = next(self.cache.glob("*.json"))
        base = json.loads(index.read_text())
        for cle, valeur in (("url", "https://autre.invalid"), ("sha256", "../chemin"),
                            ("etag", 'x\r\nAuthorization: x'), ("modification", "x\r\nX: x")):
            index.write_text(json.dumps(dict(base, **{cle: valeur})))
            with self.assertRaises(ValueError):
                ue.fts(self.cache, 2024)
        self.client.request.assert_called_once()

    def test_revalidation_forcee_du_jour(self):
        self.client.getresponse.side_effect = [reponse(supplement=VALIDATEURS), reponse(b"", 304)]
        ue.fts(self.cache, 2024)
        self.horloge.return_value += timedelta(seconds=2)
        doc = ue.fts(self.cache, 2024, revalider=True)
        self.assertEqual(doc["origine"], "revalide")
        self.assertNotIn("etag", doc)
        self.assertEqual(doc["consultation_utc"], self.horloge.return_value.isoformat())

    def test_catalogue_verifie_sans_suivre_ni_conserver_les_liens(self):
        html = (f'<optgroup label="FTS Data Sets"><option value="{self.url}">Exemple</option>'
                '<option value="https://autre.invalid/">Ignorer</option></optgroup>').encode()
        self.client.getresponse.return_value = reponse(html, mime="text/html; charset=utf-8")
        self.assertEqual(ue.page_fts(["2024"]), {
            "url": "https://ec.europa.eu/budget/financial-transparency-system/help.html",
            "sha256": hashlib.sha256(html).hexdigest(), "consultation_utc": DATE.isoformat()})
        self.client.request.assert_called_once_with("GET", "/budget/financial-transparency-system/help.html",
                                                    headers={"Accept": "text/html", "Accept-Encoding": "identity"})
        self.assertFalse(self.cache.exists())

    def test_catalogue_absent_incomplet_ou_falsifie(self):
        html = f'<optgroup label="FTS Data Sets"><option value="{self.url}"></option></optgroup>'.encode()
        for r in (reponse(html, mime="text/html"), reponse(html, statut=307, mime="text/html"),
                  reponse(html, mime="text/html", longueur=len(html) + 1),
                  reponse(html, mime="text/html", longueur=512 * 1024 + 1),
                  reponse(b"<!--" + html.replace(b"2024", b"2023") + b"-->", mime="text/html"),
                  reponse(b"<script>" + html.replace(b"2024", b"2023") + b"</script>", mime="text/html")):
            self.client.getresponse.return_value = r
            with self.assertRaises(ValueError):
                ue.page_fts([2023])
        self.client.getresponse.return_value = reponse(b"<!DOCTYPE html>", mime="text/html")
        with self.assertRaises(ValueError):
            ue.page_fts()
