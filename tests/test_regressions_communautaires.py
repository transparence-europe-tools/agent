"""Transpositions locales et fictives de B42 à B44. Voir docs/ecarts-vigilance.md."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
import ouvrages
import preflight
import preuves
import rapports
import te
import vigilance


def annexe():
    source = {"source_id": "export-fictif", "locator": "ligne 7"}
    return {
        "established_facts": [
            {"id": "a", "value_cents": 31, "evidence": dict(source)},
            {"id": "b", "value_cents": 8, "evidence": dict(source, locator="ligne 8")},
        ],
        "claims": [{"id": "total", "question": "Total annoncé ?", "label": "calculation",
                    "status": "confirmed", "confidence": "high", "evidence": [dict(source)],
                    "computation": {"operation": "somme", "operands": ["a", "b"], "result_cents": 39}}],
    }


def releve():
    doc = preflight._dossier(te)
    doc.update(id=preflight.PID, sources=[{"url": te.CORDIS, "sha256": "1" * 64}],
               fts={"initial": 7000, "variation": 0, "revise": 7000, "consomme": 500, "references": {}})
    return doc


class VigilanceLocale(unittest.TestCase):
    def refus(self, doc, motif):
        for fonction, args in ((vigilance.verifier, (doc,)), (vigilance.comparer, (doc, doc))):
            with self.subTest(fonction=fonction.__name__), self.assertRaisesRegex(ValueError, motif):
                fonction(*args)
        with self.assertRaisesRegex(ValueError, motif):
            vigilance.comparer(doc, doc, strict=True)

    def test_types_inattendus_refus_explicite(self):
        for champ in ("label", "status", "confidence", "operation"):
            for valeur in (["x"], {"x": "y"}, False, "  "):
                with self.subTest(champ=champ, valeur=valeur):
                    doc = annexe()
                    affirmation = doc["claims"][0]
                    cible = affirmation["computation"] if champ == "operation" else affirmation
                    cible[champ] = valeur
                    self.refus(doc, champ)
        doc = annexe()
        doc["hypotheses"] = [{"claim_id": "total", "plausibility": []}]
        self.refus(doc, "plausibility")

    def test_structures_invalides_et_listes_absentes(self):
        self.assertEqual(vigilance.verifier({}), "Aucune affirmation")
        for champ in ("claims", "established_facts", "hypotheses"):
            for valeur in (None, False, {}, "", ["x"]):
                with self.subTest(champ=champ, valeur=valeur):
                    self.refus({champ: valeur}, "objet|liste")
        doc = annexe()
        doc["hypotheses"] = [{"claim_id": "total", "arguments_for": "total"}]
        self.refus(doc, "liste")

    def test_mauvais_type_cordis_sans_exception_python(self):
        for c in (None, [], {"organismes": None}, {"organismes": [True]}, {"organismes": [{}]}):
            with self.subTest(c=c):
                self.refus({"cordis": c}, "CORDIS")

    def test_calcul_absent_ou_nul_sans_aval_implicite(self):
        doc = annexe()
        affirmation = doc["claims"][0]
        del affirmation["computation"]
        for valeur in ({}, {"computation": None}):
            affirmation.update(valeur)
            self.assertIn("1 calcul non vérifié", vigilance.verifier(doc))
            self.assertEqual(vigilance.comparer(doc, doc), [])
        affirmation["computation"] = {}
        self.refus(doc, "operation")

    def test_calcul_inconnu_ne_devient_pas_concordant_dans_la_preuve(self):
        doc = dict(releve(), **annexe())
        del doc["claims"][0]["computation"]
        preuve = json.loads(preuves.fiche(doc, "essai", te.eur)["json"])
        self.assertIn("non vérifié", preuve["verdict"])
        doc["cordis"].update(net=None, ecart=None)
        doc["cordis"]["organismes"][0]["net"] = None
        self.assertEqual(vigilance.calculs_non_verifies(doc), 2)
        doc["limites"].append("Données CORDIS incomplètes")
        self.assertEqual(json.loads(preuves.fiche(doc, "essai", te.eur)["json"])["verdict"], "Bloqué")

    def test_calculs_en_centimes_sans_conversion_de_booleen(self):
        doc = annexe()
        calcul = doc["claims"][0]["computation"]
        for operation, resultat in (("somme", 39), ("difference", 23), ("ratio", 388)):
            calcul.update(operation=operation, result_cents=resultat)
            self.assertEqual(vigilance.verifier(doc), "Affirmations présentes")
            for invalide in (resultat - 1, None, True, float(resultat)):
                calcul["result_cents"] = invalide
                self.refus(doc, "résultat|result_cents")
        calcul.update(operation="somme", result_cents=39)
        for operandes in ([], "ab", ["a", "inconnu"], [["a"], "b"]):
            calcul["operands"] = operandes
            self.refus(doc, "opérande")
        calcul["operands"] = ["a", "b"]
        for montant in (True, None):
            doc["established_facts"][0]["value_cents"] = montant
            self.refus(doc, "centimes|opérande")

    def test_somme_repetant_le_meme_fait(self):
        doc = annexe()
        doc["claims"][0]["computation"].update(operation="somme", operands=["a", "a"], result_cents=62)
        self.refus(doc, "dupliqué")

    def test_metadonnees_ouvrage_mal_typees(self):
        piece = te.load(ROOT / "tests/fixtures/pieces.json")["sources"][0]
        for cle in ("url", "date", "nature", "version"):
            for valeur in (True, None, [], "  "):
                with self.subTest(champ=cle, entree=valeur), self.assertRaises(ValueError):
                    rapports.sources_mission({"sources": []}, [dict(piece, **{cle: valeur})])

    def test_source_et_repere_des_faits_et_affirmations(self):
        for champ in ("source_id", "locator"):
            for valeur in (True, 7, " \t\u00a0", None, []):
                for endroit in ("fait", "objet", "liste"):
                    with self.subTest(champ=champ, valeur=valeur, endroit=endroit):
                        doc = annexe()
                        mauvaise = {"source_id": "preuve", "locator": "page 9", champ: valeur}
                        if endroit == "fait":
                            doc["established_facts"][0]["evidence"] = mauvaise
                        elif endroit == "objet":
                            doc["claims"][0]["evidence"] = mauvaise
                        else:
                            doc["claims"][0]["evidence"].append(mauvaise)
                        self.refus(doc, "preuve|evidence")
        doc = annexe()
        doc["claims"][0]["evidence"] = []
        self.refus(doc, "preuve|evidence")

    def test_comparaison_installee_ne_confirme_pas_un_calcul_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()

            def lancer(script, *args):
                return subprocess.run([sys.executable, "-B", ROOT / script, *args], text=True, cwd=home,
                                      env={"HOME": str(home), "PATH": os.environ["PATH"], "PYTHONUTF8": "1"},
                                      capture_output=True, timeout=30)

            self.assertEqual(lancer("install.py").returncode, 0)
            path = home / "essai.json"
            doc = dict(releve(), **annexe())
            del doc["claims"][0]["computation"]
            path.write_text(json.dumps(doc))
            p = lancer("kit.py", "compare", path, path)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("non vérifié", p.stdout)
            self.assertNotIn("Relevés concordants", p.stdout)
            doc["claims"][0]["label"] = []
            path.write_text(json.dumps(doc))
            p = lancer("kit.py", "compare", path, path, "--strict")
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("label", p.stderr)
            self.assertNotIn("Traceback", p.stderr)

    def test_preuve_locale_exige_une_source_et_des_lignes(self):
        doc = releve()
        self.assertIn("json", preuves.fiche(doc, "essai", te.eur))
        for cle, objet in (("url", doc["sources"][0]), ("ligne", doc["cordis"]["organismes"][0])):
            ancien = objet[cle]
            for mauvais in (True, " ", None):
                objet[cle] = mauvais
                with self.subTest(cle=cle, valeur=mauvais), self.assertRaisesRegex(ValueError, "preuve|source|ligne"):
                    preuves.fiche(doc, "essai", te.eur)
            objet[cle] = ancien

    def test_ouvrage_repere_vide_meme_si_les_montants_correspondent(self):
        fixtures = ROOT / "tests/fixtures"
        pieces = te.load(fixtures / "pieces.json")
        extrait = (fixtures / "extrait.txt").read_text()
        with tempfile.TemporaryDirectory() as tmp:
            repere = pieces["repere"]
            pieces["repere"] = "  "
            (Path(tmp) / "extrait.txt").write_text(extrait.replace(repere, "  "))
            with self.assertRaisesRegex(ValueError, "repère"):
                ouvrages.attester(Path(tmp) / "releve.json", pieces)
            pieces["sources"] = {"url": True}
            with self.assertRaisesRegex(ValueError, "source|Source"):
                ouvrages.attester(Path(tmp) / "releve.json", pieces)
