"""Tests de la création du profil dans un dossier utilisateur jetable."""
import importlib
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

# Charger la logique locale en tant que paquet, sans démarrer le SDK d'Hermès.
pkg = types.ModuleType("te_test")
pkg.__path__ = [str(Path(__file__).resolve().parents[1])]
sys.modules[pkg.__name__] = pkg
desktop = importlib.import_module("te_test.desktop")


class State(dict):
    def set(self, key, value):
        self[key] = value


class Desktop(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="bénévole ")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve() / ".hermes"
        self.base.mkdir(mode=0o700)
        self.dest = self.base / "profiles" / "te-citoyen"
        self.data = self.dest / "te-data"
        self.settings = self.data / "settings.json"
        self.state = State()
        self.other = self.base / "profiles" / "recherche"
        self.other.mkdir(mode=0o700, parents=True)
        (self.other / "config.yaml").write_text("model: test", encoding="utf-8")

    def activate(self, **prefs):
        desktop.prepare(self.other, self.state, prefs)

    def test_offline_profile(self):
        self.activate()
        self.assertTrue((self.data / "simulation" / "TE-999999999.md").exists())
        self.assertFalse((self.data / "journal.db").exists())
        self.assertFalse(self.settings.exists())
        self.assertFalse((self.dest / "auth.json").exists())
        self.assertEqual("model: test", (self.other / "config.yaml").read_text())
        self.assertIn("installé", desktop.status_text(self.base))
        self.assertFalse((self.base / "config.yaml").exists())

    def test_reload_keeps_provider_and_journal(self):
        self.activate()
        config = self.dest / "config.yaml"
        journal = self.data / "journal.db"
        config.write_text("model: personnel")
        journal.write_bytes(b"historique")
        self.activate()
        self.assertEqual(config.read_text(), "model: personnel")
        self.assertEqual(journal.read_bytes(), b"historique")

    def test_foreign_profile(self):
        self.dest.mkdir()
        (self.dest / "mon-fichier").write_bytes(b"intact")
        with self.assertRaises(ValueError):
            self.activate()
        self.assertEqual([p.name for p in self.dest.iterdir()], ["mon-fichier"])

    def test_bad_demo_no_partial_install(self):
        with patch("te_test.agent.te.demo", side_effect=ValueError("test")):
            with self.assertRaises(ValueError):
                self.activate()
        self.assertFalse(self.dest.exists())
        self.assertFalse(self.state)
        self.assertEqual(list(self.dest.parent.iterdir()), [self.other])

    def test_tombstone_respected(self):
        deleted = self.dest.parent / ".deleted"
        deleted.mkdir()
        (deleted / "te-citoyen").touch()
        self.activate()
        self.assertFalse(self.dest.exists())

    def test_moved_profile_stays_moved(self):
        self.activate()
        self.dest.rename(self.dest.with_name("archive"))
        self.activate()
        self.assertFalse(self.dest.exists())

    def test_preferences(self):
        address = "citoyen" + chr(64) + "example.invalid"
        self.activate(pseudo="Citoyen", email_bilan=address)
        cfg = json.loads(self.settings.read_text())
        self.assertEqual((cfg["email"], cfg["pseudo"], cfg["mode"]), (address, "Citoyen", "local"))
        self.assertNotIn(address, repr(self.state))
        self.assertFalse((self.data / "rapport.eml").exists())
        with self.assertRaises(ValueError):
            self.activate(email_bilan="x\nBcc: test")
        self.assertEqual(json.loads(self.settings.read_text()), cfg)
        desktop.prepare(self.base, State(), {"pseudo": "Autre"})
        self.assertEqual(json.loads(self.settings.read_text()), cfg)
        self.activate(email_bilan="", pseudo="Citoyen")
        self.assertEqual(json.loads(self.settings.read_text())["email"], "")

    def test_symlink_refused(self):
        self.activate()
        target = self.other / "config.yaml"
        self.settings.symlink_to(target)
        with self.assertRaises(ValueError):
            self.activate(pseudo="Citoyen")
        self.assertEqual(target.read_text(), "model: test")

    def test_modified_skill_is_not_replaced(self):
        self.activate()
        soul = self.dest / "SOUL.md"
        soul.write_text("personnel")
        with self.assertRaises(ValueError):
            self.activate()
        self.assertEqual(soul.read_text(), "personnel")
