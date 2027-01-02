"""Copies locales fictives. Les gabarits de réponse ne sont pas des données de mission."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
import mission


FICHE = ("Vérifie la fiche CORDIS de DEMO · 990000321 · Titre fictif · "
         "https://cordis.europa.eu/project/id/990000321/fr. "
         "Contribution maximale de l’UE dans l’export CORDIS : 1\u202f234,5\xa0€. "
         "Coordination : Institut fictif. Comparer la répartition et le plafond.")
CARTE = "DEMO\n990000321 · Analyses publiées · 0\nÀ analyser\n"
MODELE = ("\nRéponds en français. Crée obligatoirement un fichier Markdown nommé TE-990000321.md.\n"
          "Modèle exact :\n# 990000321 — <nom du projet>\n- Constat — <Contre-expertise concordante>\n"
          "- Signalement associé — <#42 ou Aucun>\nStatut : SIGNED")
CONTRE = "Contre-expertise indépendante (#42). Refais les calculs indépendamment."


class CopieSite(unittest.TestCase):
    def test_classement_et_copie_sans_champs_ajoutes(self):
        for carte in (CARTE, CARTE.replace(" · ", "\u00a0·\u00a0").replace("\n", "\r\n"),
                      "À analyser\n0 contribution\n", "Statut : À analyser\nContributions : 0\n"):
            with self.subTest(carte=carte):
                m = mission.lire(carte + FICHE + MODELE)
                self.assertEqual((m["id"], m["projet"], m["type"]), ("990000321", "DEMO", "première analyse"))
                self.assertEqual(m["chiffres"], {"plafond": "1234.5"})
                self.assertEqual(m["sources"], ["https://cordis.europa.eu/project/id/990000321/fr"])
                self.assertIsNone(m["numero"])
                self.assertNotIn("Titre fictif", str(mission.resume(m)))

    def test_carte_seule_et_indicateur_de_reprise_locale(self):
        for statut in ("Analyse en cours", "À analyser"):
            carte = CARTE.replace("À analyser", statut)
            for copie in (carte, carte + FICHE):
                with self.subTest(copie=copie):
                    m = mission.lire(copie)
                    self.assertTrue(m["carte"])
                    self.assertEqual(m["en_cours"], statut == "Analyse en cours")
                    self.assertEqual(mission.resume(m)["en_cours"], m["en_cours"])
                    self.assertIsNone(m["programme"])
                    self.assertEqual(m["id"], "990000321")
                    self.assertEqual(m["projet"], "DEMO")
            with self.assertRaises(ValueError):
                mission.lire(carte, "990000322")
        self.assertFalse(mission.lire(FICHE + "\n" + CONTRE)["carte"])

    def test_classement_ferme_aux_conflits(self):
        for carte in (CARTE + CARTE, CARTE.replace("· 0", "· 1"), CARTE.replace("DEMO", "AUTRE"),
                      CARTE.replace("· 0", "· —"), CARTE.replace("À analyser", "À confirmer"),
                      CARTE.replace("· Analyses", "· Contrôle automatique · Analyses"),
                      CARTE.replace("· Analyses", "· Signalement citoyen · Analyses"),
                      CARTE.replace("À analyser", "Analyse en cours") + "Signalement initial : #9\n",
                      CARTE + "Indice. Contre-expertise indépendante (#4).\n"):
            with self.subTest(carte=carte), self.assertRaises(ValueError):
                mission.lire(carte + FICHE)

    def test_contexte_incomplet_ou_contradictoire(self):
        for carte in ("", "À analyser\n", "0 contribution\n", "À analyser\n1 contribution\n",
                      "Analyse en cours\n0 contribution\n", CARTE + "2 contributions\n",
                      CARTE + "Analyse en cours\n", CARTE + "Type de mission : inconnu\n",
                      CARTE + "Signalement associé : #42\n", CARTE + CONTRE + "\n",
                      CARTE.replace("990000321", "990000322"), CARTE + "Type : contre-expertise\n"):
            with self.subTest(carte=carte), self.assertRaises(ValueError):
                mission.lire(carte + FICHE + MODELE)

    def test_statut_en_cours_exige_une_carte_sans_ambiguite(self):
        for forme in ("Statut : Analyse en cours", "- Statut du dossier — Analyse en cours",
                      "État : ANALYSE EN COURS", "Analyse en cours", "Analyse en cours · 0 contribution"):
            with self.subTest(forme=forme), self.assertRaises(ValueError):
                mission.lire("Dossier: 990000321\nType: Première analyse\n" + forme + "\nContributions : 0")
        for autre in ("Statut : Analyse en cours", "Statut de la mission : Corroborée",
                      "À analyser", "DEMO\n990000322 · Analyses publiées · 0\nÀ analyser",
                      "DEMO\n990000321 · Analyses publiées · 0\nAnalyse en cours"):
            with self.subTest(autre=autre), self.assertRaises(ValueError):
                mission.lire(CARTE + autre)

    def test_compteurs_supplementaires(self):
        for compte in ("2 contributions publiées", "1 contribution publiée", "2 analyses publiées",
                       "Contributions publiées : 2", "Analyses publiées · 1", "- Contributions : 1"):
            with self.subTest(compte=compte), self.assertRaises(ValueError):
                mission.lire("990000321 · Analyses publiées · 0\nÀ analyser\n" + compte)

    def test_exemple_de_restitution_ne_change_pas_le_type(self):
        guide = ("\nVérifie le constat indépendamment.\n"
                 "5. Pour une contre-expertise, refais les calculs avant de comparer au signalement initial.\n"
                 "Exemple de contre-expertise indépendante (#10).\n"
                 "Réponds directement dans le chat en français.\nContre-expertise indépendante (#11).")
        with self.assertRaises(ValueError):
            mission.lire(FICHE + guide)
        m = mission.lire(CARTE + FICHE + guide)
        self.assertEqual((m["type"], m["numero"]), ("première analyse", None))
        m = mission.lire(FICHE + "\n" + CONTRE + guide)
        self.assertEqual((m["type"], m["numero"]), ("contre-expertise", "42"))

    def test_identifiants_et_titres_ambigus(self):
        for copie in (FICHE + "\n" + FICHE.replace("321", "322"), FICHE.replace("/fr", "bad/fr"),
                      FICHE.replace("990000321/fr", "990000322/fr"), FICHE.replace("321 ·", "322 ·"),
                      FICHE + MODELE.replace("TE-990000321", "TE-990000322"),
                      FICHE.replace("cordis.europa.eu", "cordis.europa.eu.invalid"),
                      FICHE + "\nProjet : AUTRE"):
            with self.subTest(copie=copie), self.assertRaises(ValueError):
                mission.lire(CARTE + copie)

    def test_consigne_univoque_inline_et_contre_expertise(self):
        consigne = "Première analyse. Documenter les étapes et citer les lignes sources."
        m = mission.lire(FICHE + "\nContrôle automatique. " + consigne)
        self.assertEqual(m["type"], "première analyse")
        with self.assertRaises(ValueError):
            mission.lire(FICHE + "\n" + CONTRE + " " + consigne)
        for prefixe in ("", "Contrôle. "):
            m = mission.lire(FICHE + "\n" + prefixe + CONTRE + MODELE)
            self.assertEqual((m["type"], m["numero"]), ("contre-expertise", "42"))
        with self.assertRaises(ValueError):
            mission.lire(FICHE + "\n" + CONTRE + " " + CONTRE.replace("#42", "#43"))
        with self.assertRaises(ValueError):
            mission.lire(FICHE + "\nPremière analyse.\nSignalement associé : #42")


if __name__ == "__main__":
    unittest.main()
