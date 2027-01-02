"""Parcours installé dans un HOME jetable, avec réseau interdit dans chaque processus."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PID = "999997321"
FICHE = f"""<html><head><link rel="canonical" href="https://cordis.europa.eu/project/id/{PID}/fr"></head>
<body><h1 class="c-header-project__title">Projet fictif</h1>
<div class="c-project-info__overall">€ 110,00</div>
<div class="c-project-info__eu">€ 90,00</div>
<h3>Coordinateur</h3>
<div class="c-organisation c-part-info">
<div class="c-part-info__subtitle c-part-info__subtitle-alt">Contribution nette de l'UE</div>
<div class="c-part-info__content">€ {{net}}</div>
<div data-organizationrcn="1234567"></div></div></body></html>"""

# kit.py relance Python pour te.py. Ce module temporaire s'exécute dans les deux.
GARDE = """
from pathlib import Path
import sys

def interdire(event, args):
    if event.startswith("socket."):
        raise AssertionError("Accès réseau interdit")
sys.addaudithook(interdire)

if Path(sys.argv[0]).name == "te.py":
    sys.path.insert(0, str(Path(sys.argv[0]).parent))
    import cordis_http
    def charger(cible):
        with Path("lectures").open("a") as f:
            print(cible, file=f)
        return Path(cible).read_bytes()
    cordis_http.lire = lambda requete: charger("roles" if "?role " in requete else "projet")
    cordis_http.lire_fiche = lambda pid: charger("fiche-" + pid)
    Path("garde-active").touch()
"""


class CommandesSparql(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.data = self.home / ".hermes/profiles/te-citoyen/te-data"
        self.reglages = self.data / "settings.json"
        self.lectures = self.home / "lectures"
        (self.home / "sitecustomize.py").write_text(GARDE, encoding="utf-8")
        self.cli(script="install.py")
        self.archive = self.home / "export fictif.zip"
        with zipfile.ZipFile(self.archive, "w") as z:
            z.writestr("project.csv", "id;ecMaxContribution;totalCost;status;startDate;endDate;title\n"
                       f"{PID};90;110;SIGNED;2025-01-01;2027-12-31;Projet fictif\n")
            z.writestr("organization.csv", "projectID;organisationID;role;country;rcn;ecContribution;netEcContribution\n"
                       f"{PID};999998001;coordinator;BE;1234567;90;90\n")
        self.comparer = ("comparer-cordis", PID, "--cordis", self.archive)

    def cli(self, *args, code=0, script="kit.py"):
        env = {"HOME": str(self.home), "PYTHONPATH": str(self.home), "PYTHONUTF8": "1", "PATH": os.environ["PATH"]}
        marque = self.home / "garde-active"
        marque.unlink(missing_ok=True)
        p = subprocess.run([sys.executable, "-B", ROOT / script, *args], env=env, cwd=self.home,
                           text=True, capture_output=True, timeout=20)
        self.assertEqual(p.returncode, code, p.stdout + p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        if script == "kit.py":
            self.assertTrue(marque.exists(), p.stderr)
        return p.stderr if code else p.stdout

    def test_refus_par_defaut_et_ancien_profil(self):
        self.assertIn("désactivé", self.cli("config-sparql", "etat"))
        self.assertFalse(self.reglages.exists())
        for cfg in ({}, {"sparql_enabled": 1}, {"sparql_enabled": "true"}):
            self.reglages.write_text(json.dumps(cfg))
            self.assertIn("désactivé", self.cli(*self.comparer, "--sparql", code=1))
        self.assertFalse(self.lectures.exists())
        self.assertEqual(list(self.data.iterdir()), [self.reglages])

    def test_double_accord_et_prevol_avant_lecture(self):
        self.cli("config-sparql", "activer")
        self.assertIn("désactivé", self.cli(*self.comparer, "--actualiser", code=1))
        self.cli(*self.comparer, "--spar", code=2)
        self.assertIn("Identifiant", self.cli("comparer-cordis", PID + '")', "--cordis", self.archive,
                                             "--sparql", code=1))
        module = self.data.parent / "skills/transparence-europe/preflight.py"
        with module.open("a", encoding="utf-8") as f:
            f.write("\ndef b34(te):\n    raise ValueError('panne fictive')\n")
        self.assertIn("B34", self.cli(*self.comparer, "--sparql", code=1))
        self.assertFalse(self.lectures.exists())
        self.assertEqual(list(self.data.iterdir()), [self.reglages])

    def reference(self):
        return {p: p.read_bytes() for p in self.data.rglob("*")
                if p.is_file() and ".cordis-sparql" not in p.parts}

    def preparer(self, **options):
        self.cli("config-sparql", "activer")
        self.cli("config", "--pseudo", "Essai_01")
        self.cli("analyse", PID, "--cordis", self.archive)
        self.assertFalse(self.lectures.exists())
        self.assertFalse((self.data / ".cordis-sparql").exists())
        avant = self.reference()
        self.assertIn(self.data / "journal.db", avant)
        self.assertIn(self.data / PID / (PID + ".json"), avant)
        self.reponses(**options)
        return avant

    def test_graphe_seul_ne_lit_aucune_page_meme_avec_accord_sparql(self):
        avant = self.preparer()
        sortie = self.cli(*self.comparer, "--sparql")
        self.assertIn("contrôle partiel", sortie)
        self.assertIn("non consultée", sortie)
        self.assertIn("Paiements définitifs inconnus", sortie)
        self.assertCountEqual(self.lectures.read_text().splitlines(), ["projet", "roles"])
        self.assertEqual(avant, self.reference())

    def test_diagnostic_isole_de_la_reference_et_du_journal(self):
        avant = self.preparer()
        self.cli("--update", script="install.py")
        self.cli("--check", script="install.py")
        self.assertIs(json.loads(self.reglages.read_bytes())["sparql_enabled"], True)
        sortie = self.cli(*self.comparer, "--sparql", "--lire-fiche")
        self.assertIn("concordance numérique", sortie)
        self.assertIn(f"https://cordis.europa.eu/project/id/{PID}/fr", sortie)
        self.assertEqual(avant, self.reference())
        self.cli("config-sparql", "desactiver")
        self.assertEqual(json.loads(self.reglages.read_bytes())["pseudo"], "Essai_01")
        self.assertIn("désactivé", self.cli(*self.comparer, "--sparql", "--lire-fiche", code=1))
        self.assertCountEqual(self.lectures.read_text().splitlines(), ["projet", "roles", "fiche-" + PID])

    def test_roles_absents_avertissement_sans_blocage(self):
        avant = self.preparer(roles_vides=True)
        sortie = self.cli(*self.comparer, "--sparql", "--lire-fiche")
        self.assertIn("Avertissement", sortie)
        self.assertCountEqual(self.lectures.read_text().splitlines(), ["projet", "roles", "fiche-" + PID])
        self.assertEqual(avant, self.reference())

    def test_net_fiche_divergent_meme_avec_cache_sparql(self):
        avant = self.preparer()
        self.cli(*self.comparer, "--sparql", "--lire-fiche")
        self.reponses(net="89,99")
        erreur = self.cli(*self.comparer, "--sparql", "--lire-fiche", code=1)
        self.assertIn("net", erreur.lower())
        self.assertCountEqual(self.lectures.read_text().splitlines(),
                              ["projet", "roles", "fiche-" + PID, "fiche-" + PID])
        self.assertEqual(avant, self.reference())

    def reponses(self, net="90,00", roles_vides=False):
        (self.home / ("fiche-" + PID)).write_text(FICHE.format(net=net), encoding="utf-8")

        def uri(type_):
            return f"http://data.europa.eu/s66/resource/{type_}/00000000-0000-0000-0000-000000000001"

        def ecrire(nom, **valeurs):
            ligne = {k: {"type": "uri" if v.startswith("http:") else "literal", "value": v}
                     for k, v in dict(id=PID, p=uri("projects"), **valeurs).items()}
            lignes = [] if nom == "roles" and roles_vides else [ligne]
            (self.home / nom).write_text(json.dumps({"head": {"vars": list(ligne)},
                                                    "results": {"bindings": lignes}}))

        ecrire("projet", titre="Projet fictif", debut="2025-01-01", fin="2027-12-31",
               cout="110", deviseCout="EUR", subvention=uri("grants"), aide="90", deviseAide="EUR")
        ecrire("roles", role=uri("organisationroles"), fonction="coordinator", organisme=uri("organisations"),
               refOrg="999998001", part=uri("grantpayments"), montant=uri("monetaryamounts"), valeur="90", devise="EUR")
