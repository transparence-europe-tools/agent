"""Contrôles v6 hors ligne. Tous les libellés et montants sont fictifs."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from check_md import controler_texte
from privacy import _semble_personne, possible_name

PATH = Path("TE-999999999.md")
FICHE = "https://cordis.europa.eu/project/id/999999999/fr"
EXPORT = "https://ec.europa.eu/budget/financial-transparency-system/download/2025_FTS_dataset_en.csv"
DOCUMENT = f"""# 999999999 — SIMULATION — données fictives

- Date de vérification — 2025-07-30
- Modèle — Non précisé
- Constat — Analyse simple
- Résultat du calcul — Calcul reproduit
- Signalement associé — Aucun
- Pertinence — Impact à confirmer

## Conclusion
Confiance : Moyen, car les pièces sont incomplètes.
## Financement et calcul
Convention: 999999999
Plafond UE: 10 €
Coût total: 15 €
Coordinateur: Zylorix SAS
Pays du coordinateur: BE
Début: 2025-01-01
Fin: 2025-06-01
Statut: SIGNED
[1] Nature : export. Version : test. Consulté le 2025-07-30.
Engagement initial FTS: 10 €
Variation FTS: 0 €
Paiements FTS: 4 €
Part payée: 40 %
[2] Nature : export. Version : test. Consulté le 2025-07-30.

## Objectifs et résultats
Objectifs examinés.
## Pertinence et limites
[1] Fiche à vérifier.
## Sources
[1] {FICHE}
[2] {EXPORT}
[3] Non utilisée
"""


class Filtres(unittest.TestCase):
    def erreurs(self, text):
        return controler_texte(PATH, text)[0]

    def test_organismes(self):
        for label in ("Zylorix SAS", "Institut Zylorix", "ZYLORIX GmbH"):
            with self.subTest(label=label):
                self.assertFalse(_semble_personne(label))
                self.assertEqual(self.erreurs(DOCUMENT.replace("Zylorix SAS", label)), [])
        for label in ("", "Zylorix", "Élyx Zorvane", "élyx zorvane sarl", "SAS",
                      "Zorvane, Élyx", "Élyx\nZorvane SA", "Fondation Élyx Zorvane",
                      "M. Zorvane", "Dre Zorvane", "É. Zorvane", "Zorvane SARL ASBL"):
            with self.subTest(label=label):
                self.assertTrue(_semble_personne(label))
                self.assertTrue(self.erreurs(DOCUMENT.replace("Zylorix SAS", label)))

    def test_noms(self):
        for nom in ("Dr. Zorvane", "Dre\nzorvane", "Mme Zorvane", "É. Zorvane",
                    "ÉLYX\r\nZORVANE ASBL", "Élyx\\\nZorvane", "Élyx de la Zorvane",
                    "Élyx\u200b Zorvane SARL", "Élyx\n\nZorvane", "Élyx\u2028Zorvane"):
            with self.subTest(nom=nom):
                self.assertTrue(possible_name(nom))
                for original in ("SIMULATION", "Objectifs examinés"):
                    self.assertIn("Nom potentiel", str(self.erreurs(DOCUMENT.replace(original, nom))))

    def test_sources_precises(self):
        self.assertEqual(self.erreurs(DOCUMENT), [])
        self.assertEqual(self.erreurs(DOCUMENT.replace(EXPORT, "Non utilisée")
                                     .replace("[2] Nature : export. Version : test. Consulté le 2025-07-30.", "[1] Données de test.")), [])
        for old, new in ((FICHE, FICHE + "?redirect"),
                         (FICHE, FICHE.replace("999999999", "999999998")),
                         (FICHE, "https://ailleurs.invalid/ commentaire"),
                         (FICHE, FICHE.replace(".eu/", ".eu" + chr(64) + "ailleurs.invalid/")),
                         (EXPORT, EXPORT.replace("2025", "20xx")),
                         (EXPORT, EXPORT + "#fragment"),
                         (EXPORT, EXPORT.replace("download", "other")),
                         (EXPORT, FICHE), ("[3] Non utilisée", "[3] " + FICHE)):
            with self.subTest(new=new):
                self.assertTrue(self.erreurs(DOCUMENT.replace(old, new)))

    def test_corps_sans_liens(self):
        for lien in ("https://ailleurs.invalid", FICHE, "[lien](/chemin)",
                     "[1](//exemple.invalid)", "[1]: /local", "[1]\n(./local)",
                     "ailleurs.invalid", "hTTps://ailleurs", "&#104;ttps://test",
                     "mailto:contact", "<a\nhref='chemin'>", "[2](javascript:test)",
                     "https：／／ailleurs", "h\u200bttps://ailleurs", "[3]"):
            with self.subTest(lien=lien):
                self.assertTrue(self.erreurs(DOCUMENT.replace("Objectifs examinés.", lien)))

    def test_champs_repetes(self):
        for ligne in ("  Convention: 999999999", "Coordinateur: Zylorix SAS",
                      "Paiements FTS: 7 €", "Part payée : 9 %", "- Modèle — test"):
            with self.subTest(ligne=ligne):
                self.assertTrue(self.erreurs(DOCUMENT.replace("Objectifs examinés.", ligne)))
