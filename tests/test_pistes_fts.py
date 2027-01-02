"""Données budgétaires fictives. Une piste ne valide aucun paiement."""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
import te


PID = "999999321"
AUTRE = "999999322"
SUJET = PID + " - TEST - TEXTE FICTIF À NE PAS RECOPIER"
REF = "ABC.0000001.1"


def ligne(ref=REF, projet="N/A - Not applicable", sujet=SUJET, sigle="TEST",
          valeurs=("90", "-10", "80", "30")):
    return [projet, ref, sujet, sigle, *valeurs]


class PistesFTS(unittest.TestCase):
    def lecture(self, *exports):
        with tempfile.TemporaryDirectory() as d:
            fichiers = []
            for i, contenu in enumerate(exports):
                annee = str(2024 + i)
                p = Path(d) / (annee + ".csv")
                with p.open("w", encoding="utf-8-sig", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["Project ID", "Reference (Budget)", "Subject of grant or contract",
                                "Project Acronym", *te.FIELDS])
                    w.writerows(contenu)
                fichiers.append(annee + "=" + str(p))
            limites = set()
            _, fts = te.read_fts(PID, fichiers, limites)
        if "piste" in fts:
            self.assertIn("Piste textuelle FTS non confirmée", limites)
            self.assertTrue(all(fts[k] is None for k in te.LABELS))
            self.assertNotIn("FICTIF", json.dumps(fts))
        return fts, limites

    def test_deux_references_reprises_douze_fois(self):
        autre = ligne(ref="ABC.0000001.2", projet="", valeurs=("1,920", "10", "1,930", "900.25"))
        f, limites = self.lecture([ligne(), autre] * 12, [])
        self.assertIn("Aucun rapprochement FTS exact", limites)
        self.assertEqual(f["references"], {})
        p = f["piste"]
        self.assertEqual((p["annee"], p["lignes"], p["corroboration"]), ("2024", 24, "absente"))
        self.assertEqual([p[k] for k in te.LABELS], [201000, 0, 201000, 93025])
        self.assertEqual(p["references"][REF]["lignes"], [["2024", i] for i in range(2, 26, 2)])
        self.assertEqual(p["references"][REF]["valeurs"], [9000, -1000, 8000, 3000])
        self.assertEqual(p["limites"], [])

    def test_les_identifiants_exacts_gardent_la_priorite(self):
        f, limites = self.lecture([ligne(projet=PID)] * 2)
        self.assertFalse(limites)
        self.assertNotIn("piste", f)
        self.assertEqual(f["revise"], 8000)

    def test_aucun_indice_sur_identifiant_plus_long_ou_autre_projet(self):
        for sujet in ("0" + SUJET, PID + "9", "è" + PID, PID + "Z", "_" + PID):
            with self.subTest(sujet=sujet):
                f, _ = self.lecture([ligne(sujet=sujet), ligne(projet=AUTRE)])
                self.assertNotIn("piste", f)

    def test_sigle_seul_et_libelles_ambigus_sans_chiffres(self):
        for row in (ligne(sujet="Projet fictif", sigle=PID),
                    ligne(sujet="Appui au dossier " + PID),
                    ligne(sujet=SUJET + " et " + AUTRE),
                    ligne(sujet=PID + "-3 - TEXTE")):
            with self.subTest(row=row):
                f, _ = self.lecture([row])
                p = f["piste"]
                self.assertIsNone(p["revise"])
                self.assertTrue(p["limites"])
                self.assertFalse(p["references"])

    def test_reference_inexploitable_ou_libre_non_copiee(self):
        for ref in ("", "N/A", "../TEXTE", "FICTIF.1234", "AZ.12/34.texte"):
            with self.subTest(ref=ref):
                f, _ = self.lecture([ligne(ref=ref)])
                self.assertFalse(f["piste"]["references"])
                self.assertIsNone(f["piste"]["consomme"])

    def test_reference_partagee_avec_hors_cible_dans_les_deux_ordres(self):
        autre = ligne(projet=AUTRE)
        for lignes in ([autre, ligne()], [ligne(), autre]):
            with self.subTest(lignes=lignes):
                f, _ = self.lecture(lignes)
                self.assertTrue(f["piste"]["limites"])
                self.assertIsNone(f["piste"]["revise"])

    def test_valeur_absente_contradictoire_ou_non_numerique(self):
        for valeurs in (("100", "", "90", "40"), ("N/A", "0", "90", "40"),
                        ("100", "-10", "95", "40"), ("100", "0", "100", "101"),
                        ("100", "0", "100", "-1"), ("texte", "0", "100", "40")):
            with self.subTest(valeurs=valeurs):
                f, _ = self.lecture([ligne(valeurs=valeurs), ligne(ref="ABC.2")])
                self.assertTrue(f["piste"]["limites"])
                self.assertTrue(all(f["piste"][k] is None for k in te.LABELS))

    def test_conflit_entre_lignes_jamais_regle_par_la_derniere(self):
        autre = ligne(valeurs=("90", "-10", "80", "31"))
        for lignes in ([ligne(), autre, ligne()], [autre, ligne(), ligne()]):
            f, _ = self.lecture(lignes)
            self.assertIsNone(f["piste"]["revise"])
            self.assertEqual(f["piste"]["references"][REF]["valeurs"], [None] * 4)

    def test_millesimes_sans_identifiant_non_additionnes(self):
        f, _ = self.lecture([ligne()], [ligne()])
        p = f["piste"]
        self.assertIsNone(p["annee"])
        self.assertIsNone(p["revise"])
        self.assertFalse(p["references"])
        self.assertEqual(set(p["par_annee"]), {"2024", "2025"})
        self.assertEqual(p["par_annee"]["2024"][REF]["valeurs"][2], 8000)

    def test_autre_millesime_exact_ne_vaut_pas_paiement(self):
        for exports in (([ligne()], [ligne(projet=PID)]), ([ligne(projet=PID)], [ligne()])):
            with self.subTest(exports=exports):
                f, _ = self.lecture(*exports)
                p = f["piste"]
                self.assertEqual(p["corroboration"], "concordante")
                self.assertNotEqual(p["annee_exacte"], p["annee"])
                self.assertEqual(p["revise"], 8000)
                self.assertEqual(f["references"][REF]["valeurs"][2], 8000)

    def test_autre_millesime_divergent_ou_partiel(self):
        for autre, attendu in ((ligne(projet=PID, valeurs=("90", "-10", "80", "32")), "conflit"),
                               (ligne(projet=PID, ref="ABC.17"), "partielle")):
            f, _ = self.lecture([ligne()], [autre])
            p = f["piste"]
            self.assertEqual(p["corroboration"], attendu)
            self.assertIsNone(p["revise"])

    def test_seconde_source_incomplete_ne_confirme_pas_la_piste(self):
        exactes = [ligne(projet=PID), ligne(projet=PID, ref="N/A")]
        f, _ = self.lecture([ligne()], exactes)
        self.assertEqual(f["piste"]["corroboration"], "partielle")
        self.assertIsNone(f["piste"]["revise"])

    def test_meme_export_pas_de_corroboration_independante(self):
        f, _ = self.lecture([ligne(), ligne(projet=PID)])
        self.assertEqual(f["piste"]["corroboration"], "partielle")
        self.assertIsNone(f["piste"]["revise"])

    def test_reference_exacte_partagee_avec_un_autre_projet(self):
        for ref in (REF, "autre-code"):
            a = ligne(projet=PID, ref=ref)
            b = ligne(projet=AUTRE, ref=ref, valeurs=("87", "0", "87", "82"))
            for lignes in ([a, b], [b, a]):
                f, limites = self.lecture(lignes)
                self.assertTrue(all(f[k] is None for k in te.LABELS))
                self.assertIn("Référence budgétaire partagée avec une ligne hors cible", limites)
