"""Le choix du magasin de certificats est limité au processus de collecte macOS."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class LanceurUE(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.venv = self.home / ".hermes/hermes-agent/venv"
        self.commande = Path(__file__).resolve().parents[1] / "agent/lancer.sh"
        self.pem = self.venv / "lib/python3.11/site-packages/certifi/cacert.pem"
        self.pem.parent.mkdir(parents=True)
        self.pem.write_text("test fictif")
        for fichier, corps in ((self.home / "uname", "echo Darwin"),
                               (self.venv / "bin/python", """
if [ "$1" = -ISB ]; then
    case "$3" in *print*) echo 3.11;; esac
    exit 0
fi
echo "${SSL_CERT_FILE-absent}"
""")):
            fichier.parent.mkdir(parents=True, exist_ok=True)
            fichier.write_text("#!/bin/sh\n" + corps)
            fichier.chmod(0o700)

    def certificat(self, commande="analyser-mission", **options):
        env = {"HOME": str(self.home), "PATH": str(self.home) + os.pathsep + os.environ["PATH"], **options}
        return subprocess.check_output(["sh", self.commande, commande], env=env, text=True).strip()

    def test_portee_limitee_au_lanceur(self):
        self.assertEqual(self.certificat(), str(self.pem))
        self.assertEqual(self.certificat("selftest"), "absent")
        self.assertEqual(self.certificat(SSL_CERT_FILE="personnalise"), "personnalise")
        self.assertEqual(self.certificat(SSL_CERT_DIR="personnalise"), "absent")

    def test_ressource_absente_ou_liee(self):
        self.pem.unlink()
        self.assertEqual(self.certificat(), "absent")
        self.pem.symlink_to(self.home / "uname")
        self.assertEqual(self.certificat(), "absent")
