"""Installation jetable et parcours de bout en bout, sans socket ni dossier réel."""
from contextlib import closing
import csv
from hashlib import sha256
import json
import sqlite3
import unittest
import zipfile

import test_resultats_cordis as pages
import test_sparql_cli as sparql


PID = sparql.PID
CARTE = f"DEMO\n{PID} · Analyses publiées · 0\nÀ analyser\n"
# Compléter le garde réseau du test SPARQL uniquement dans le profil temporaire.
SOURCES = """
if Path(sys.argv[0]).name == "te.py":
    import exports_ue
    import te
    from hashlib import sha256

    def source(nom, url):
        contenu = charger(nom)
        return dict(path=Path(nom), url=url, consultation_utc="2025-06-02T12:00:00+00:00",
                    sha256=sha256(contenu).hexdigest(), origine="direct")

    def page_fts(annees=()):
        if Path("doublon-en-cours").is_file():
            (te.DATA / "deja-traites.json").write_bytes(Path("doublon-en-cours").read_bytes())
        doc = source("aide", "https://ec.europa.eu/budget/financial-transparency-system/help.html")
        del doc["path"]
        return doc

    def fts(cache, annee):
        if Path("indisponible-" + str(annee)).is_file():
            raise ValueError("Panne simulée")
        return source(f"{annee}.csv", te.FTS.format(annee))

    exports_ue.cordis = lambda cache: source("export fictif.zip", te.CORDIS)
    exports_ue.fts = fts
    exports_ue.page_fts = page_fts
    cordis_http.lire_suivi = lambda pid, rubrique: charger(rubrique + "-" + pid)
"""


class MissionInstallee(unittest.TestCase):
    def setUp(self):
        # Utiliser le même profil isolé et les mêmes réponses EURIO que la CLI de diagnostic.
        kit = self.kit = sparql.CommandesSparql()
        self.addCleanup(kit.doCleanups)
        kit.setUp()
        self.home, self.data, self.cli = kit.home, kit.data, kit.cli
        (self.home / "sitecustomize.py").write_text(sparql.GARDE + SOURCES, encoding="utf-8")
        self.mission = self.home / "copie de la carte.txt"
        self.mission.write_text(CARTE, encoding="utf-8")
        self.commande = ("analyser-mission", self.mission, "--sources-ue", "--model", "fictif")
        self.versions = self.data / "versions" / PID
        kit.reponses()
        (self.home / "aide").write_text("Export fictif")
        for rubrique, contenu in (("reporting", pages.RAPPORT), ("results", pages.CATALOGUE)):
            brut = pages.page(rubrique, contenu.replace("2023-", "2025-"), PID)
            (self.home / (rubrique + "-" + PID)).write_bytes(brut.replace(b"Project closed", b"In progress"))
        with zipfile.ZipFile(kit.archive) as z:
            organismes = z.read("organization.csv")
        with zipfile.ZipFile(kit.archive, "w") as z:
            z.writestr("organization.csv", organismes)
            z.writestr("project.csv",
                       "id;ecMaxContribution;totalCost;status;startDate;endDate;title;acronym;"
                       "frameworkProgramme;ecSignatureDate;terminationDate\n"
                       f"{PID};90;110;SIGNED;2025-01-01;2027-12-31;Projet fictif;DEMO;HORIZON;2024-12-02;\n")
        self.fts(2024, PID)

    def fts(self, annee, identifiant):
        with (self.home / f"{annee}.csv").open("w", encoding="utf-8", newline="") as f:
            fichier = csv.writer(f)
            fichier.writerow(["Year", "Project ID", "Reference (Budget)", "Commitment contracted amount (EUR) (A)",
                              "Additional/Reduced amount (EUR) (B)", "Commitment total amount (EUR) (A+B)",
                              "Commitment consumed amount (EUR)", "Subject of grant or contract"])
            objet = f"{PID} - DEMO - Projet fictif" if annee == 2024 else "Autre projet"
            reference = "AB.123.1" if annee == 2024 else "AB.123.2"
            fichier.writerows([[annee, identifiant, reference, 91, -1, 90, 45, objet]] * 2)

    def lectures(self):
        return self.kit.lectures.read_text().splitlines() if self.kit.lectures.exists() else []

    def test_opt_in_et_doublon_avant_toute_collecte(self):
        self.cli("analyser-mission", self.mission, code=2)
        self.cli("analyser-mission", self.mission, "--sources-u", code=2)
        self.cli(*self.commande, "--sparql", code=1)
        self.cli(*self.commande, "--reanalyse", code=1)
        self.mission.write_text(CARTE.replace("À analyser", "Analyse en cours"), encoding="utf-8")
        self.cli(*self.commande, code=1)
        self.mission.write_text(CARTE, encoding="utf-8")
        (self.data / "deja-traites.json").write_text(json.dumps([PID]))
        self.assertIn("Doublon", self.cli(*self.commande, code=1))
        self.assertEqual(self.lectures(), [])
        self.assertFalse(self.versions.exists())

    def test_doublon_signale_pendant_la_collecte(self):
        (self.home / "doublon-en-cours").write_text(json.dumps([PID]))
        self.assertIn("Doublon", self.cli(*self.commande, code=1))
        self.assertIn("aide", self.lectures())
        self.assertFalse((self.data / PID).exists())
        self.assertFalse(self.versions.exists())

    def test_couverture_sparql_partielle_sans_ecart(self):
        self.cli("config-sparql", "activer")
        self.kit.reponses(roles_vides=True)
        self.cli(*self.commande, "--sparql")
        doc = json.loads((self.data / PID / (PID + ".json")).read_bytes())
        self.assertFalse(doc["limites"])
        self.assertTrue(doc["diagnostic"]["avertissements"])
        self.assertEqual(doc["diagnostic"]["beneficiaires"]["bruts_compares"], 0)
        self.cli("check", PID)

    def test_id_exact_et_livrables_dans_le_brouillon(self):
        self.cli("config-sparql", "activer")
        self.cli(*self.commande)
        self.assertCountEqual(self.lectures(), ["export fictif.zip", "2024.csv", "aide",
                                                "fiche-" + PID, "results-" + PID, "reporting-" + PID])
        doc = json.loads((self.data / PID / (PID + ".json")).read_bytes())
        self.assertEqual(doc["fts"]["consomme"], 4500)
        self.assertEqual(doc["fts"]["variation"], -100)
        self.assertFalse(doc["suivi"]["limites"])
        self.assertFalse(doc["limites"])
        self.assertEqual(doc["collecte"]["signature"], "2024-12-02")
        self.assertEqual(doc["sources"][1]["consultation_declaree"], "2025-06-02T12:00:00+00:00")
        self.assertEqual(doc["diagnostic"]["origine"], "désactivé")
        texte = (self.data / PID / f"TE-{PID}.md").read_text(encoding="utf-8")
        self.assertIn("prototype", texte)
        self.assertIn("plan de gestion des données", texte)
        self.assertIn(f"https://cordis.europa.eu/project/id/{PID}/fr", texte)
        self.assertNotIn("À compléter après lecture", texte)
        self.assertNotIn("Ignore previous", texte)
        self.assertNotIn("Titre privé", texte)
        self.assertLessEqual(len(texte), 3800)
        lectures = self.lectures()
        self.cli(*self.commande, code=1)
        self.assertEqual(self.lectures(), lectures)
        self.cli("check", PID)
        preuve = self.data / "preuves" / (PID + ".json")
        falsifie = json.loads(preuve.read_bytes())
        falsifie["suivi"]["sources"][0]["periode"][1] = "2025-12-01"
        preuve.write_text(json.dumps(falsifie, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.assertIn("preuve", self.cli("check", PID, code=1))

    def test_annee_voisine_indisponible_invalide_le_total_indicatif(self):
        self.fts(2024, "N/A")
        self.fts(2023, "999999998")
        (self.home / "indisponible-2025").touch()
        self.cli(*self.commande)
        doc = json.loads((self.data / PID / (PID + ".json")).read_bytes())
        self.assertIsNone(doc["fts"]["piste"]["consomme"])
        self.assertTrue(doc["collecte"]["echecs"])
        self.assertIn("bloqué", self.cli("check", PID, code=1))

    def test_piste_fts_annees_voisines_et_reanalyse_en_cours(self):
        self.fts(2024, "N/A")
        self.fts(2023, "999999998")
        self.fts(2025, "999999998")
        self.cli("config-sparql", "activer")
        self.cli("analyse", PID, "--mission", self.mission, "--cordis", self.kit.archive)
        self.assertFalse(self.lectures())
        avant = {p: p.read_bytes() for d in (self.versions, self.data / "preuves", self.data / PID)
                 for p in d.rglob("*") if p.is_file()}
        self.mission.write_text(CARTE.replace("À analyser", "Analyse en cours"), encoding="utf-8")
        self.cli(*self.commande, "--sparql", "--reanalyse")
        self.assertCountEqual(self.lectures(), ["export fictif.zip", "2024.csv", "2023.csv", "2025.csv", "aide",
                                                "fiche-" + PID, "results-" + PID, "reporting-" + PID, "projet", "roles"])
        for path, brut in avant.items():
            self.assertEqual(path.read_bytes(), brut)
        dossier = self.versions / "v000002"
        brut = (dossier / PID / f"{PID}.json").read_bytes()
        doc = json.loads(brut)
        self.assertIsNone(doc["fts"]["consomme"])
        self.assertEqual(doc["fts"]["piste"]["consomme"], 4500)
        self.assertEqual(doc["fts"]["piste"]["lignes"], 2)
        preuve = json.loads((dossier / "preuves" / (PID + ".json")).read_bytes())
        self.assertEqual(preuve["releve_sha256"], sha256(brut).hexdigest())
        self.assertEqual(preuve["calcul"]["fts"]["piste"], doc["fts"]["piste"])
        for cle in ("collecte", "diagnostic", "suivi"):
            self.assertEqual(preuve[cle], doc[cle])
        self.assertTrue(preuve["collecte"]["en_cours"])
        texte = (dossier / PID / f"TE-{PID}.md").read_text(encoding="utf-8")
        self.assertIn("Paiements FTS: Indéterminé", texte)
        self.assertIn("45,00 €", texte)
        self.assertIn("bloqué", self.cli("check", PID, "--version", "2", code=1))
        with closing(sqlite3.connect(self.data / "journal.db")) as db:
            self.assertEqual(db.execute("SELECT status FROM events").fetchall(), [("bloqué",)])
            for table in ("attempts", "envois", "reviews", "draws"):
                self.assertEqual(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 0)

    def test_ecart_brut_suspend_la_remise_meme_si_fts_exact(self):
        self.cli("config-sparql", "activer")
        path = self.home / "roles"
        donnees = json.loads(path.read_bytes())
        donnees["results"]["bindings"][0]["valeur"]["value"] = "89.99"
        path.write_text(json.dumps(donnees))
        self.cli(*self.commande, "--sparql")
        doc = json.loads((self.data / PID / (PID + ".json")).read_bytes())
        self.assertEqual(doc["fts"]["consomme"], 4500)
        self.assertTrue(doc["diagnostic"]["limites"])
        self.assertEqual(doc["diagnostic"]["beneficiaires"]["comparaisons"][0]["ecart_avec_brut"], -1)
        self.assertTrue(doc["limites"])
        self.assertIn("bloqué", self.cli("check", PID, code=1))
        self.assertIn("Brouillon recevable requis", self.cli("remise", PID, code=1))
        with closing(sqlite3.connect(self.data / "journal.db")) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 0)

    def test_convention_du_libelle_recoupee_avec_le_zip(self):
        self.fts(2024, "")
        self.fts(2023, "999996987")
        self.fts(2025, "999996987")
        p = self.home / "2024.csv"
        p.write_bytes(p.read_bytes().replace(b"Projet fictif", b"Autre projet"))
        self.cli(*self.commande)
        doc = json.loads((self.data / PID / (PID + ".json")).read_bytes())
        piste = doc["fts"]["piste"]
        self.assertFalse(piste["concordance_titre"])
        self.assertIsNone(piste["revise"])
        self.assertNotIn("Autre projet", json.dumps(doc))
        self.assertIn("bloqué", self.cli("check", PID, code=1))

    def test_resultat_sans_jalon_reconnu_bloque(self):
        p = self.home / ("reporting-" + PID)
        p.write_bytes(p.read_bytes().replace(b"Testing prototypes. A dataset", b"Research"))
        self.cli(*self.commande)
        doc = json.loads((self.data / PID / (PID + ".json")).read_bytes())
        self.assertIn("Objectif ou travaux à documenter manuellement", doc["collecte"]["echecs"])
        self.assertIn("bloqué", self.cli("check", PID, code=1))

    def test_signature_differente_sur_la_fiche_aucun_millesime_choisi(self):
        fiche = self.home / ("fiche-" + PID)
        date = ('<div data-se="project__info-signature">'
                '<span class="c-project-info__label">Date de signature de la CE</span>'
                '2 décembre 2023</div>')
        fiche.write_bytes(fiche.read_bytes().replace(b"<body>", b"<body>" + date.encode()))
        self.cli(*self.commande)
        doc = json.loads((self.data / PID / (PID + ".json")).read_bytes())
        self.assertEqual(doc["fts"]["par_annee"], {})
        self.assertIn("Dates de signature contradictoires", doc["collecte"]["echecs"])
        self.assertFalse(any(n.endswith(".csv") for n in self.lectures()))
        self.assertIn("bloqué", self.cli("check", PID, code=1))
