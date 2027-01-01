"""Un seul dossier synthétique et des références budgétaires inventées."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
import te


class Arrondis(unittest.TestCase):
    def fts(self, *valeurs):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "essai.csv"
            with p.open("w", newline="") as out:
                w = csv.writer(out)
                w.writerow(["Project ID", "Reference (Budget)", *te.FIELDS])
                for ref, montant, variation, total in valeurs:
                    w.writerow(["9999987", ref, montant, variation, total, "1.00"])
            limites = set()
            _, f = te.read_fts("9999987", ["2025=" + str(p)], limites)
            return f, limites

    def test_residu_isole_et_trace_une_seule_fois(self):
        for a, b, diff in (("19.89", "20", 11), ("19.96", "20", 4), ("20.49", "20", -49)):
            with self.subTest(a=a):
                row = ("REF", a, "0", b)
                f, lim = self.fts(row, row)
                self.assertFalse(lim)
                self.assertEqual(f["revise"], 2000)
                self.assertEqual(f["arrondis"], {"REF": diff})
                self.assertEqual(len(f["references"]["REF"]["lignes"]), 2)

    def test_ne_pas_arrondir_les_operandes(self):
        f, lim = self.fts(("REF", "20.49", "-0.60", "20"))
        self.assertFalse(lim)
        self.assertEqual(f["arrondis"], {"REF": 11})
        self.assertEqual(f["variation"], -60)

    def test_pas_de_tolerance_generale(self):
        for a, b in (("19.50", "20"), ("20.50", "20"), ("19.99", "20.01"),
                     ("19", "20"), ("20.01", "20.02"), ("", "20")):
            with self.subTest(a=a, b=b):
                f, lim = self.fts(("REF", a, 0, b))
                self.assertTrue(lim)
                self.assertIsNone(f["revise"])

    def test_conflit_meme_apres_arrondi(self):
        f, lim = self.fts(("REF", "10.89", "0", "11"), ("REF", "10.91", "0", "11"))
        self.assertTrue(lim)
        self.assertIsNone(f["revise"])
        self.assertEqual(f["arrondis"], {})

    def test_conflit_non_attribue_a_la_premiere_ligne(self):
        # Même référence, montant révisé identique mais somme initiale manquante.
        # Une répétition de la ligne valide ne doit pas effacer le conflit.
        lacune = ("REF", "", "0", "11")
        arrondi = ("REF", "10.89", "0", "11")
        autre = ("AUTRE", "1.96", "0", "2")
        for rows in ((lacune, arrondi, arrondi), (arrondi, lacune, arrondi)):
            with self.subTest(premier=rows[0][1]):
                f, lim = self.fts(*rows, autre)
                self.assertIn("Conflit de montants pour une même référence FTS", lim)
                self.assertIsNone(f["revise"])
                self.assertEqual(f["arrondis"], {"AUTRE": 4})
