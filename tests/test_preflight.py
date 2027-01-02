"""Cas synthétiques communs à unittest et au prévol exécuté par l'agent."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
import preflight
import te
from vigilance import comparer


class Bancs(unittest.TestCase):
    """Un résultat indépendant par banc, sans réimplémenter les assertions."""


def cas(numero):
    def test(self):
        getattr(preflight, f"b{numero:02d}")(te)
    return test


for numero in range(1, 40):
    setattr(Bancs, f"test_b{numero:02d}", cas(numero))


class Protection(unittest.TestCase):
    def test_premier_echec_bloquant(self):
        with patch.object(preflight, "b34", side_effect=RuntimeError("simulation")), \
             patch.object(preflight, "b35") as suivant:
            with self.assertRaisesRegex(ValueError, "B34"):
                preflight.run()
            suivant.assert_not_called()
        preflight.run()

    def test_aucun_fichier_ni_reseau_pendant_le_prevol(self):
        with patch("builtins.open", side_effect=AssertionError), \
             patch("io.open", side_effect=AssertionError), \
             patch("socket.socket", side_effect=AssertionError), \
             patch("sqlite3.connect", side_effect=AssertionError):
            preflight.run()

    def test_seul_un_couple_d_instants_utc_valides_est_ignore(self):
        doc = preflight._dossier(te)
        for valeur in (None, "", "date-fictive", "2026-01-01T12:00:00"):
            b = preflight._dossier(te)
            b["provenance"]["date_extraction_utc"] = valeur
            self.assertEqual(comparer(doc, b), ["/provenance/date_extraction_utc"])
        b = preflight._dossier(te)
        del b["provenance"]["date_extraction_utc"]
        self.assertEqual(comparer(doc, b), ["/provenance/date_extraction_utc"])
        self.assertEqual(comparer({"date_extraction_utc": "2026-01-01T00:00:00Z"},
                                  {"date_extraction_utc": "2026-01-02T00:00:00Z"}), ["/date_extraction_utc"])

    def test_substitution_export_fts_pendant_lecture(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "export.csv"
            path.write_text(",".join(["Project ID", "Reference (Budget)", *te.FIELDS]) + "\n")
            def changer(fichier):
                signature = vrai_digest(fichier)
                with fichier.open("a") as stream:
                    stream.write("999999907,TEST.1,100,0,100,10\n")
                return signature
            vrai_digest = te.digest
            with patch.object(te, "digest", side_effect=changer):
                with self.assertRaisesRegex(ValueError, "modifié"):
                    te.read_fts(preflight.PID, ["2025=" + str(path)], set())

    def test_limite_v6_liens_et_sauts_de_ligne_compris(self):
        with tempfile.TemporaryDirectory() as tmp:
            dossier = Path(tmp)
            te.demo(dossier)
            md = dossier / "TE-999999999.md"
            texte = md.read_text(encoding="utf-8").replace("Consultation inconnue.", "Consulté le 2025-01-05.")
            def controler(longueur):
                extra = "a" * (longueur - len(texte))
                corps = texte.replace("## Conclusion\n", "## Conclusion\n" + extra, 1)
                return te.controler_texte(md, corps, "999999999")
            self.assertEqual(controler(3800), ([], 3800))
            erreurs, compte = controler(3801)
            self.assertEqual(compte, 3801)
            self.assertTrue(any("3800" in cause for cause in erreurs))

    def test_arrondi_et_resultat_sur_rapport_reel_du_kit(self):
        with tempfile.TemporaryDirectory() as tmp:
            dossier = Path(tmp)
            te.demo(dossier)
            obj = json.loads((dossier / "999999999.json").read_text())
            obj["fts"]["consomme"] = 3125
            obj["cordis"]["plafond"] = 100_000
            self.assertIn("3,13 % du plafond", te.render(obj))
            for ecart, attendu in ((None, "Indéterminé"), (1, "Contesté"), (0, "Calcul reproduit")):
                obj["cordis"]["ecart"] = ecart
                self.assertIn("- Résultat du calcul — " + attendu, te.render(obj))


if __name__ == "__main__":
    unittest.main()
