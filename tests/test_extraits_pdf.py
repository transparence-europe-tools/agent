"""PDF entièrement synthétiques, sans réseau ni installation de dépendances."""
from datetime import date, timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "agent"))
import extraits_pdf as pdf
import ouvrages

URL = "https://www.eca.europa.eu/exemple-fictif.pdf"
JOUR = "2025-12-14"
POPPLER = all(shutil.which(n) for n in ("pdfinfo", "pdftotext"))


def document(*pages):
    """Construire les objets, la police et les véritables décalages de la table xref."""
    objets = ["<< /Type /Catalog /Pages 2 0 R >>", "",
              "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    enfants = []
    for texte in pages:
        n = len(objets) + 1
        enfants.append(f"{n} 0 R")
        flux = "BT /F1 12 Tf 40 740 Td " + " 0 -20 Td ".join(f"({l}) Tj" for l in texte.splitlines()) + " ET"
        objets.extend([f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 500 800] "
                       f"/Resources << /Font << /F1 3 0 R >> >> /Contents {n + 1} 0 R >>",
                       f"<< /Length {len(flux)} >>\nstream\n{flux}\nendstream"])
    objets[1] = f"<< /Type /Pages /Kids [{' '.join(enfants)}] /Count {len(pages)} >>"
    corps = "%PDF-1.4\n"
    xref = f"xref\n0 {len(objets) + 1}\n0000000000 65535 f \n"
    for i, objet in enumerate(objets, 1):
        xref += f"{len(corps):010d} 00000 n \n"
        corps += f"{i} 0 obj\n{objet}\nendobj\n"
    return (corps + xref + f"trailer\n<< /Size {len(objets) + 1} /Root 1 0 R >>\n"
            f"startxref\n{len(corps)}\n%%EOF\n").encode("ascii")


@unittest.skipUnless(os.name == "posix", "Utiliser macOS, Linux ou WSL.")
class Extraits(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.pdf = self.home / "un rapport.pdf"
        self.pdf.write_bytes(document("Autre page", "Estimation initiale : 100 EUR\nEstimation finale : 120 EUR"))
        self.sortie = self.home / "extrait.txt"

    def extraire(self, page=2, url=URL, jour=JOUR):
        return pdf.extraire(self.pdf, page, url, jour, self.sortie)

    @unittest.skipUnless(POPPLER, "Poppler local facultatif.")
    def test_cli_pdf_deux_pages_et_preuve_du_moteur(self):
        p = subprocess.run([sys.executable, "-B", BASE / "agent/extraits_pdf.py", self.pdf,
                            "--page", "2", "--url", URL, "--date", JOUR, "--sortie", self.sortie],
                           env={"HOME": str(self.home), "PATH": os.environ["PATH"]}, cwd=self.home,
                           text=True, capture_output=True, timeout=30)
        self.assertEqual(p.returncode, 0, p.stderr)
        resultat = json.loads(p.stdout)
        self.assertNotIn("Estimation", p.stdout)
        self.assertNotIn(str(self.home), p.stdout)
        self.assertFalse(resultat["origine_authentifiee"])
        self.assertEqual(resultat["pdf_sha256"], sha256(self.pdf.read_bytes()).hexdigest())
        self.assertEqual(resultat["extrait_sha256"], sha256(self.sortie.read_bytes()).hexdigest())
        texte = self.sortie.read_text()
        self.assertTrue(texte.startswith(URL + "#page=2\nPage physique 2\nConsultation " + JOUR))
        self.assertNotIn("Autre page", texte)
        self.assertIn(resultat["pdf_sha256"], texte)
        self.assertEqual(self.sortie.stat().st_mode & 0o077, 0)
        pieces = dict(sources=[resultat["source"]], repere=resultat["repere"], initial=10_000, final=12_000)
        self.assertEqual(ouvrages.attester(self.home / "pieces.json", pieces),
                         dict(initial=True, final=True, sha256=resultat["extrait_sha256"]))
        pieces["repere"] = "Page physique 1"
        self.assertFalse(ouvrages.attester(self.home / "pieces.json", pieces)["initial"])

    @unittest.skipUnless(POPPLER, "Poppler local facultatif.")
    def test_page_vide_et_page_inexistante(self):
        with self.assertRaisesRegex(ValueError, "inexistante"):
            self.extraire(3)
        self.pdf.write_bytes(document(""))
        with self.assertRaisesRegex(ValueError, "scannée"):
            self.extraire(1)
        self.assertFalse(self.sortie.exists())

    def test_absence_poppler(self):
        with patch.object(pdf.shutil, "which", return_value=None), self.assertRaisesRegex(ValueError, "Poppler"):
            self.extraire()
        self.assertFalse(self.sortie.exists())

    def test_validation_avant_toute_lecture(self):
        with patch.object(pdf, "_lire") as lecture:
            for n in (0, 2001, -1, True, 1.2, "1-3"):
                with self.subTest(n=n), self.assertRaises(ValueError):
                    self.extraire(n)
            for lien in (URL + "#page=1", URL + "?jeton=x", URL.replace("https:", "http:"),
                         URL.replace("europa.eu", "europa.eu.invalid"), URL.replace("exemple", "dupont"),
                         URL.replace("exemple", "%64upont"), URL.replace("exemple", "../"),
                         URL + "\n", URL.replace("www.", "x@www.")):
                with self.subTest(lien=lien), self.assertRaises(ValueError):
                    self.extraire(url=lien)
            for jour in (None, "20251214", "2025-02-30", (date.today() + timedelta(days=1)).isoformat()):
                with self.assertRaises(ValueError):
                    self.extraire(jour=jour)
            lecture.assert_not_called()

    def test_montant_absent_reste_inconnu(self):
        info = "Pages: 2\nForm: none\nJavaScript: no\nEncrypted: no\n"
        with patch.object(pdf, "_poppler", side_effect=[info, "Estimation initiale : 100 EUR"]):
            r = self.extraire()
        pieces = dict(sources=[r["source"]], repere=r["repere"], initial=10_000, final=0)
        bilan = ouvrages.attester(self.home / "pieces.json", pieces)
        self.assertTrue(bilan["initial"])
        self.assertFalse(bilan["final"])

    def test_pdfinfo_non_fiable(self):
        for mention in ("JavaScript: yes", "Form: AcroForm", "Encrypted: yes", "Pages: 1", "Pages: 2001"):
            champs = {"Pages": "2", "Form": "none", "JavaScript": "no", "Encrypted": "no"}
            cle, valeur = mention.split(": ")
            champs[cle] = valeur
            info = "\n".join(f"{k}: {v}" for k, v in champs.items())
            with patch.object(pdf, "_poppler", return_value=info) as lecteur, self.assertRaises(ValueError):
                self.extraire()
            self.assertEqual(lecteur.call_count, 1)
            self.assertFalse(self.sortie.exists())

    def test_texte_incertain_ou_prive(self):
        info = "Pages: 2\nForm: none\nJavaScript: no\nEncrypted: no\n"
        for texte in ("Jean\nDupont", "jean dupont", "dupont", "Tél. 000000000", "Identifiant @",
                      "Texte\ufffd", "Texte\x00", "https://exemple.invalid", "Signature 0123456789"):
            with self.subTest(texte=texte), patch.object(pdf, "_poppler", side_effect=[info, texte]):
                with self.assertRaises(ValueError) as erreur:
                    self.extraire()
                self.assertNotIn(texte, str(erreur.exception))
                self.assertFalse(self.sortie.exists())

    def test_pas_de_script_ni_pdf_tronque_ou_trop_gros(self):
        with patch.object(pdf, "_poppler") as lecteur:
            for brut in (b"", b"%PDF-1.4", b"%PDF-1.4 /OpenAction %%EOF", b"%PDF-1.4 /Java#53cript %%EOF",
                         b"%PDF-1.4 /EmbeddedFile %%EOF", b"%PDF-1.4 /Encrypt %%EOF"):
                self.pdf.write_bytes(brut)
                with self.assertRaises(ValueError):
                    self.extraire()
            with self.pdf.open("wb") as f:
                f.truncate(pdf.MAX_PDF + 1)
            with self.assertRaises(ValueError):
                self.extraire()
            lecteur.assert_not_called()

    def test_pas_de_lien_ni_remplacement(self):
        with patch.object(pdf, "_page", return_value="Rapport fictif"):
            self.sortie.write_text("original")
            with self.assertRaises(FileExistsError):
                self.extraire()
            self.assertEqual(self.sortie.read_text(), "original")
            self.sortie.unlink()
            self.sortie.symlink_to(self.pdf)
            with self.assertRaises(FileExistsError):
                self.extraire()
            self.pdf = self.sortie
            with self.assertRaises(ValueError):
                self.extraire()
