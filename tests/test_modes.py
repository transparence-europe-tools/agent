"""Les trois guides sont lisibles sans Hermès et inclus dans tous les modes."""
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
import check_md
import rapports

PORTABLE = ROOT / "skills/transparence-europe"
RUBRIQUES = {"methode.md", "sources.md", "format.md"}


class Modes(unittest.TestCase):
    def test_editions_synchronisees(self):
        subprocess.run([sys.executable, "-ISB", str(ROOT / "outils/synchroniser.py"), "--check"], check=True)
        prompt = (ROOT / "PROMPT.md").read_text(encoding="utf-8")
        self.assertEqual(prompt.count("````"), 2)
        bloc = prompt.split("````")[1]
        for nom in RUBRIQUES:
            texte = (ROOT / "agent/references" / nom).read_text(encoding="utf-8")
            self.assertEqual(texte, (PORTABLE / "references" / nom).read_text(encoding="utf-8"))
            self.assertEqual(bloc.count(texte), 1)
        self.assertIn("creativecommons.org/licenses/by/4.0/", bloc)
        self.assertIn("ad15de92", bloc)
        self.assertNotRegex(bloc, r"\]\((?!https://)")

    def test_competences_courtes_et_autonomes(self):
        for dossier in (ROOT / "agent", PORTABLE):
            contenu = (dossier / "SKILL.md").read_text(encoding="utf-8")
            self.assertTrue(contenu.startswith("---\nname: transparence-europe\ndescription: "))
            self.assertLess(len(contenu), 2000)
            liens = re.findall(r"\]\(([^)]+)\)", contenu)
            self.assertTrue({"references/" + nom for nom in RUBRIQUES}.issubset(liens))
            for lien in liens:
                chemin = dossier / lien
                self.assertTrue(chemin.is_file() and chemin.resolve().is_relative_to(dossier))
        self.assertNotRegex(contenu, r"lancer\.sh|[Hh]erm[eè]s|te\.py")

    def test_exemple_fictif_du_prompt(self):
        exemple = (ROOT / "PROMPT.md").read_text(encoding="utf-8").split("## Exemple fictif de raisonnement")[1]
        millions = 100_000_000
        calcul = rapports.variation(90 * millions, 108 * millions)
        self.assertIn(f"108 − 90 = +{calcul['ecart'] // millions} M€", exemple)
        self.assertIn(f"+{calcul['variation_dixiemes'] // 10} %", exemple)
        self.assertIn("Paiement et part de l’UE inconnus", exemple)

    def test_fiche_non_lue_reservee_au_brouillon(self):
        pid = "999999999"
        lignes = ["[1] Nature : export local. Version : test. Consulté le 2025-01-02.",
                  "[2] Fiche non consultée. Contributions nettes à vérifier.", "## Sources",
                  "[1] https://data.europa.eu/exemple", f"[2] https://cordis.europa.eu/project/id/{pid}/fr",
                  "[3] Non utilisée"]
        for contenu, brouillon, valide in ((lignes, True, True), (lignes, False, False),
                                            (["Selon [2], le coût est établi.", *lignes], True, False)):
            erreurs = []
            check_md.verifier_sources(contenu, pid, erreurs, brouillon=brouillon)
            self.assertEqual(not erreurs, valide, erreurs)

    def test_format_aligne_avec_le_controle_local(self):
        texte = (PORTABLE / "references/format.md").read_text(encoding="utf-8")
        modele = texte.split("```text\n")[1].split("```")[0]
        self.assertEqual(re.findall(r"^- (.*?) — ", modele, re.M), check_md.CHAMPS)
        self.assertEqual(re.findall(r"^## (.+)", modele, re.M), list(rapports.ORDRE))
        self.assertEqual(re.findall(r"^\[(\d)\]", modele, re.M), ["1", "2", "3"])
        self.assertIn(f"{check_md.MAX_CHARS:,}".replace(",", " "), texte)
