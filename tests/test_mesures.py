"""Jeux synthétiques SQLite en mémoire, sans profil ni réseau."""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
import mesures

A, B, C, D = "99001", "99002", "99003", "99004"


class Mesures(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("CREATE TABLE events(seq INTEGER PRIMARY KEY,pid,status,fingerprint,reference,instant)")
        self.db.execute("CREATE TABLE reviews(pid,position,kind,concordance,instant)")
        self.db.execute("BEGIN IMMEDIATE")
        mesures.init(self.db)
        self.assertTrue(self.db.in_transaction)

    def event(self, pid, statut):
        self.db.execute("INSERT INTO events VALUES(NULL,?,?,'empreinte-test','ref-test','2027-01-01T00:00:00Z')",
                        (pid, statut))

    def review(self, pid, accord, genre="échantillon"):
        self.db.execute("INSERT INTO reviews VALUES(?,10,?,?,'2027-01-01T00:00:00Z')",
                        (pid, genre, accord))

    def export(self):
        result = mesures.export(self.db, self.folder)
        contenu = (self.folder / "journal.json").read_text(encoding="utf-8")
        self.assertEqual(result, json.loads(contenu))
        self.assertNotIn("ref-test", contenu)
        self.assertNotIn("empreinte-test", contenu)
        self.assertNotIn("usage-test", contenu)
        self.stats = (self.folder / "stats.md").read_text(encoding="utf-8")
        return result

    def test_compteurs_fournisseur_sans_supposer_le_cache(self):
        self.assertEqual(mesures.compteurs({"prompt_tokens": 120, "completion_tokens": 3,
                                           "total_tokens": 123}), (120, None, 3))
        for invalide in ([], {}, {"usage": None}, {"input_tokens": 1, "prompt_tokens": 1},
                         {"input_tokens": 4, "output_tokens": 6, "total_tokens": 11},
                         {"input_tokens": 4, "cache_read_input_tokens": 10}):
            with self.assertRaises(ValueError):
                mesures.compteurs(invalide)

    def test_inconnus_et_ouverture_sans_clic(self):
        vide = self.export()["cumul"]
        for nom in ("taux_blocage", "taux_confirmation", "taux_concordance"):
            self.assertIsNone(vide[nom])
        self.event(A, "indéterminé")
        self.event(B, "absence vérifiée")
        self.event(C, "validé")
        r = self.export()
        self.assertEqual(r["cumul"]["traites"], 3)
        self.assertEqual(r["cumul"]["envoyes"], 0)
        self.assertIsNone(r["cumul"]["taux_confirmation"])
        self.assertIsNone(r["tokens_par_dossier"][A]["total"])
        self.assertIn("inconnu", self.stats)

    def test_blocages_tentatives_et_confirmations(self):
        self.event(A, "bloqué")
        mesures.blocked(self.db, A, "analyse", "sources")
        mesures.blocked(self.db, A, "check", "personne")
        self.event(A, "brouillon")
        self.event(A, "indéterminé")
        self.event(A, "non confirmé")
        self.event(A, "confirmé")
        self.event(B, "non confirmé")
        self.event(C, "confirmé")
        mesures.blocked(self.db, D, "decision", "prevol")
        r = self.export()
        s = r["cumul"]
        self.assertEqual([s[k] for k in ("traites", "bloques", "envoyes", "confirmes")], [4, 2, 3, 2])
        self.assertEqual((s["taux_blocage"], s["taux_confirmation"]), (50, 66.67))
        self.assertIn("66,67 %", self.stats)
        self.assertEqual(r["sessions"][0]["dossiers"][A]["blocages"][1]["motif"], "personne")
        for args in ((A, "check", "texte libre"), (B, "inconnu", "autre"), ("xyz", "check", "autre")):
            with self.assertRaises(ValueError):
                mesures.blocked(self.db, *args)

    def test_dernier_avis_par_dossier_et_desaccords_conserves(self):
        self.review(A, "oui", "initial")
        self.review(B, "non")
        self.review(B, "oui")
        self.review(C, "non")
        r = self.export()
        s = r["cumul"]
        self.assertEqual((s["accords"], s["relus"], s["taux_concordance"]), (1, 2, 50))
        self.assertEqual((s["desaccords"], s["desaccords_historiques"]), (1, 2))
        self.assertEqual(len(r["sessions"][0]["dossiers"][B]["avis"]), 2)

    def test_bornes_independantes_et_cumul(self):
        for accord, statut in (("non", "non confirmé"), ("oui", "confirmé")):
            if accord == "oui":
                self.assertEqual(mesures.start(self.db), 2)
                self.assertEqual(mesures.start(self.db), 3)
                mesures.init(self.db)
            self.event(A, statut)
            self.review(A, accord)
            mesures.blocked(self.db, B, "begin", "reservation")
            mesures.record_tokens(self.db, A, "usage-test-" + accord, 300, 40, 30)
        r = self.export()
        premiere, vide, derniere = r["sessions"]
        self.assertEqual(vide["dossiers"], {})
        self.assertEqual(r["session_active"], 3)
        self.assertEqual(premiere["statistiques"]["taux_confirmation"], 0)
        self.assertEqual(derniere["statistiques"]["taux_confirmation"], 100)
        for session in (premiere, derniere):
            self.assertEqual(session["dossiers"][A]["tokens"]["total"], 330)
            self.assertEqual(len(session["dossiers"][B]["blocages"]), 1)
            self.assertEqual(len(session["dossiers"][A]["avis"]), 1)
        self.assertEqual(r["cumul"]["traites"], 2)
        self.assertEqual(r["cumul"]["envoyes"], 1)
        self.assertEqual(r["cumul"]["taux_concordance"], 100)
        self.assertEqual(r["cumul"]["desaccords_historiques"], 1)
        self.assertEqual(r["tokens_par_dossier"][A]["total"], 660)

    def test_mesures_uniques_et_partielles(self):
        record = mesures.record_tokens
        self.assertTrue(record(self.db, A, "usage-test", 100, 80, 10))
        mesures.start(self.db)
        self.assertFalse(record(self.db, A, "usage-test", 100, 80, 10))
        for args in ((A, "usage-test", 101, 80, 10), (B, "usage-test", 100, 80, 10),
                     (A, "vide"), (A, "test", 1, 2), (A, "test", -1), (A, "test", True),
                     (A, "espaces interdits", 0), (A, "test", 2**63), ("x", "test", 0)):
            with self.assertRaises(ValueError):
                record(self.db, *args)
        record(self.db, B, "usage-test-b", 30, None, 0)
        record(self.db, C, "usage-test-c", 5, 5, 3)
        record(self.db, C, "usage-test-c2", 4, 2)
        r = self.export()
        self.assertEqual(r["cumul"]["traites"], 0)
        t = r["tokens_par_dossier"]
        self.assertEqual(t[A], dict(mesures=1, entree=100, cache=80, hors_cache=20, sortie=10, total=110))
        self.assertEqual(t[B]["total"], 30)
        self.assertIsNone(t[B]["hors_cache"])
        self.assertEqual(t[C]["entree"], 9)
        self.assertIsNone(t[C]["total"])

    def test_aucun_lien_et_remplacement_atomique(self):
        cible = self.folder / "cible"
        cible.write_text("existant")
        stats = self.folder / "stats.md"
        journal = self.folder / "journal.json"
        journal.write_text("existant")
        for link in (stats.symlink_to, stats.hardlink_to):
            link(cible)
            with self.assertRaises(ValueError):
                self.export()
            self.assertEqual(cible.read_text(), "existant")
            self.assertEqual(journal.read_text(), "existant")
            stats.unlink()
        lien = self.folder / "alias"
        lien.symlink_to(self.folder, target_is_directory=True)
        with self.assertRaises(OSError):
            mesures.export(self.db, lien)
        with patch.object(mesures.os, "replace", side_effect=OSError("interruption fictive")):
            with self.assertRaises(OSError):
                self.export()
        self.assertEqual(journal.read_text(), "existant")
        self.assertEqual(set(self.folder.iterdir()), {lien, cible, journal})
        self.export()
        self.assertEqual(journal.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
