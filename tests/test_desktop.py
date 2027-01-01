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

    def previous(self, version="0.2.0"):
        installer = importlib.import_module("te_test.install")
        with patch.object(installer, "VERSION", version):
            self.activate(pseudo="Citoyen")
        self.stamp = self.dest / ".te-install.json"
        # Le profil précédent n’avait pas le paramètre « automatic ».
        settings = json.loads(self.settings.read_text())
        settings.pop("automatic", None)
        self.settings.write_text(json.dumps(settings))

    def test_reanalyse_apres_migration_040_rc1(self):
        import subprocess
        self.previous("0.4.0-rc1")
        model = self.dest / "config.yaml"
        model.write_text("model: local")
        settings = self.settings.read_bytes()
        ident = "essai-007"
        dossier = self.data / ident
        dossier.mkdir()
        original = {"TE-essai-007.md": "Mon annotation", "lecture.md": "Ma lecture", "calcul.json": "{}"}
        for name, text in original.items():
            (dossier / name).write_text(text)
        self.activate()
        self.assertEqual(model.read_text(), "model: local")
        self.assertEqual(self.settings.read_bytes(), settings)
        cli = [sys.executable, "-B", str(self.dest / "skills/transparence-europe/te.py")]
        fixtures = Path(__file__).resolve().parent / "fixtures"
        for _ in range(2):
            subprocess.run(cli + ["rapport", str(fixtures / "ouvrage.md"), "--pieces",
                                  str(fixtures / "pieces.json"), "--reanalyse"], check=True, capture_output=True)
        history = subprocess.check_output(cli + ["versions", ident], text=True)
        self.assertEqual([line.split()[0] for line in history.splitlines()], ["v000001", "v000002", "v000003"])
        for name, text in original.items():
            self.assertEqual((dossier / name).read_text(), text)
            self.assertEqual((self.data / "versions" / ident / "v000001" / ident / name).read_text(), text)
        self.assertFalse((self.data / "journal.db").exists())

    def test_migration_rc1_sans_perte(self):
        self.previous("0.3.0-rc1")
        before = self.settings.read_bytes()
        self.activate()
        self.assertEqual(self.settings.read_bytes(), before)
        self.assertEqual(json.loads(self.stamp.read_text())["version"], importlib.import_module("te_test.install").VERSION)
        self.assertEqual(len(list(self.dest.parent.glob(".te-backup-*"))), 1)

    @unittest.skipUnless(sys.platform in {"darwin", "linux"}, "Lanceur POSIX")
    def test_lanceur_hors_du_dossier_et_sans_python_systeme(self):
        import subprocess
        self.activate()
        dossier = self.base.parent / ".hermes/hermes-agent/venv/bin"
        dossier.mkdir(parents=True)
        (dossier / "python").symlink_to(sys.executable)
        env = {"HOME": str(self.base.parent), "PATH": "/inexistant"}
        cmd = ["/bin/sh", str(self.dest / "skills/transparence-europe/lancer.sh")]
        for arg, rc, text in [("selftest", 0, "39 bancs"), ("status", 0, "Mode local"), ("intrus", 2, "usage")]:
            run = subprocess.run(cmd + [arg], env=env, cwd=self.base.parent, capture_output=True, text=True)
            self.assertEqual(run.returncode, rc, run.stderr)
            self.assertIn(text, run.stdout + run.stderr)

    def test_silent_setup_and_upgrade_keep_local_files(self):
        from contextlib import redirect_stdout
        from io import StringIO
        installer = importlib.import_module("te_test.install")
        out = StringIO()
        with redirect_stdout(out):
            self.previous()
            config = self.dest / "config.yaml"
            config.write_text("model: personnel")
            journal = self.data / "journal.db"
            journal.write_bytes(b"historique")
            files = [config, journal, self.settings, self.data / "simulation" / "TE-999999999.md"]
            expected = [f.read_bytes() for f in files]
            self.activate()
            self.assertEqual(json.loads(self.stamp.read_text())["version"], installer.VERSION)
            self.activate()
            self.assertEqual([f.read_bytes() for f in files], expected)
            self.activate(pseudo="Benevole")
            self.assertEqual(json.loads(self.settings.read_text())["pseudo"], "Benevole")
        self.assertEqual(out.getvalue(), "")
        backups = list(self.dest.parent.glob(".te-backup-*/.te-install.json"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(json.loads(backups[0].read_text())["version"], "0.2.0")

    def test_upgrade_only_creator_and_inactive_profile(self):
        self.previous()
        old = self.stamp.read_bytes()
        with self.assertRaises(ValueError):
            desktop.prepare(self.base, State(), {})
        lock = self.dest / "gateway.lock"
        lock.touch()
        with self.assertRaises(ValueError):
            self.activate()
        lock.unlink()
        with patch("te_test.agent.preflight.b07", side_effect=RuntimeError("simulation")):
            with self.assertRaisesRegex(ValueError, "B07"):
                self.activate()
        self.assertEqual(old, self.stamp.read_bytes())
        self.assertFalse(list(self.dest.parent.glob(".te-*")))

    def test_newer_profile_is_not_downgraded(self):
        self.previous("9.0.0")
        with self.assertRaises(ValueError):
            self.activate()
        self.assertEqual(json.loads(self.stamp.read_text())["version"], "9.0.0")

    def test_previous_modified_profile_not_replaced(self):
        self.previous()
        old = self.stamp.read_bytes()
        soul = self.dest / "SOUL.md"
        soul.write_text("édition locale")
        with self.assertRaises(ValueError):
            self.activate()
        self.assertEqual(soul.read_text(), "édition locale")
        self.assertEqual(old, self.stamp.read_bytes())

    def test_migration_rc2_adresse_locale(self):
        self.previous("0.3.0-rc2")
        cfg = json.loads(self.settings.read_text())
        address = "test" + chr(64) + "example.invalid"
        cfg.update(automatic=False, mode="local", url="", email=address)
        self.settings.write_text(json.dumps(cfg))
        before = self.settings.read_bytes()
        self.activate()
        self.activate()
        self.assertEqual(self.settings.read_bytes(), before)
        self.assertNotIn(address, desktop.status_text(self.base))
        self.assertIn("installé", desktop.status_text(self.base))
        self.assertEqual(json.loads(self.stamp.read_text())["version"],
                         importlib.import_module("te_test.install").VERSION)

    def test_anciens_reglages_incompatibles_signales_sans_ecriture(self):
        self.previous("0.3.0-rc2")
        cfg = json.loads(self.settings.read_text())
        for url, automatic in (("https://exemple.invalid", False), (cfg["url"], True)):
            with self.subTest(automatic=automatic):
                cfg.update(automatic=automatic, mode="assiste", url=url)
                self.settings.write_text(json.dumps(cfg))
                before = self.settings.read_bytes()
                self.activate()
                self.activate(pseudo="Benevole")
                status = desktop.status_text(self.base)
                self.assertIn("Mission bloquée", status)
                self.assertNotIn(url, status)
                self.assertEqual(self.settings.read_bytes(), before)
