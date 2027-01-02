"""Aucun navigateur. Les horloges, votes et tentatives sont simulés."""
import sqlite3
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
import garde
import te


class Garde(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("create table events(seq integer primary key,pid,status,fingerprint,reference,instant)")
        garde.init(self.db)

    def test_un_tirage_stable_par_bloc_et_confirmation_seule(self):
        with patch.object(garde.secrets, "randbelow", side_effect=[0, 9]) as rand:
            for rank in range(1, 24):
                pid = str(990000000 + rank)
                if rank in (4, 14):
                    with self.assertRaisesRegex(ValueError, "decision"):
                        garde.decision(self.db)
                pos, kind = garde.decision(self.db, draw=True)
                self.assertEqual((pos, kind), (rank, "initial" if rank <= 3 else
                                               "échantillon" if rank in (4, 23) else "ordinaire"))
                self.assertEqual((pos, kind), garde.decision(self.db, draw=True))
                if kind == "échantillon":
                    with self.assertRaises(ValueError):
                        garde.verify_review(self.db, pid, pos, kind, "a")
                    garde.review(self.db, pid, pos, kind, "a", "non")
                    with self.assertRaises(ValueError):
                        garde.verify_review(self.db, pid, pos, kind, "a")
                    garde.review(self.db, pid, pos, kind, "a", "oui")
                    garde.verify_review(self.db, pid, pos, kind, "a")
                    with self.assertRaises(ValueError):
                        garde.verify_review(self.db, pid, pos, kind, "b")
                else:
                    with self.assertRaises(ValueError):
                        garde.review(self.db, pid, pos, kind, "a", "oui")
                te.event(self.db, pid, "indéterminé")
                with self.assertRaises(ValueError):
                    garde.decision(self.db)
                te.event(self.db, pid, "confirmé")
            self.assertEqual(rand.call_count, 2)
            self.assertEqual(self.db.execute("select slot from draws order by block").fetchall(), [(1,), (10,)])

    def test_deux_series_de_remises_locales_sans_begin(self):
        with patch.object(garde.secrets, "randbelow", side_effect=[0, 9]) as tirage:
            for rang in range(1, 24):
                pid = str(990000000 + rang)
                choisi = rang in (4, 23)
                if rang <= 3 or choisi:
                    with self.assertRaisesRegex(ValueError, "relecture"):
                        garde.remettre(self.db, pid, "test", False, None)
                if choisi:
                    self.assertFalse(garde.remettre(self.db, pid, "test", True, "non"))
                    self.assertEqual(garde.decision(self.db), (rang, "échantillon"))
                self.assertTrue(garde.remettre(self.db, pid, "test", rang <= 3 or choisi,
                                               "oui" if choisi else None))
                if rang == 2:
                    te.event(self.db, pid, "confirmé")
                with self.assertRaisesRegex(ValueError, "déjà remis"):
                    garde.remettre(self.db, pid, "test", True, None)
            self.assertEqual(tirage.call_count, 2)
            self.assertEqual(self.db.execute("select position from remises where kind='échantillon' "
                                             "order by position").fetchall(), [(4,), (23,)])
            self.assertEqual(self.db.execute("select count(*) from attempts").fetchone()[0], 0)

    def test_horloge_bornes_et_expiration_anticipee(self):
        start = datetime(2026, 2, 1, 7, tzinfo=timezone.utc)
        value = "2026-02-01T08:00:00+01:00"
        self.assertEqual(garde.reservation(value, start + timedelta(seconds=1799)), start + timedelta(minutes=30))
        for seconds in (-1, 1800, 3000):
            with self.assertRaises(ValueError):
                garde.reservation(value, start + timedelta(seconds=seconds))
        for bad in ("2026-02-01T07:00:00", "demain", ""):
            with self.assertRaises(ValueError):
                garde.reservation(bad, start)
        with self.assertRaises(ValueError):
            garde.reservation(value, start + timedelta(seconds=15), "2026-02-01T07:00:14Z")

    def test_domaine_et_redirections(self):
        for origin in garde.ORIGINS:
            garde.page_url(origin + "/?lang=fr", origin)
            for suffix in (".invalid", "@faux.invalid", ":8443", "//faux.invalid", "\\faux.invalid",
                           ".invalid/", " ", "\t", "%2einvalid"):
                with self.assertRaises(ValueError):
                    garde.page_url(origin + suffix, origin)
        with self.assertRaises(ValueError):
            garde.page_url("https://ancienne.invalid", garde.SITE)

    def test_nom_de_competence_unique_et_option_explicite(self):
        skills = list((ROOT / "agent").rglob("SKILL.md"))
        self.assertEqual(len(skills), 1)
        self.assertIn("\nname: transparence-europe\n", skills[0].read_text())
        self.assertIs(te.DEFAULT["automatic"], False)
        for flag in ("true", 1, True):
            with self.assertRaises(ValueError):
                te.validate(dict(te.DEFAULT, automatic=flag))
