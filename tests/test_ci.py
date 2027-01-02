"""Contrat minimal du contrôle sur les PR, sans réseau ni jeton GitHub."""
from pathlib import Path
import re
import unittest


class IntegrationContinue(unittest.TestCase):
    def test_pr_sans_secret_et_dependances_epinglees(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/tests.yml").read_text()
        self.assertIn("\n  pull_request:\n", workflow)
        for interdit in ("pull_request_target", "secrets.", "write-all", ": write", "self-hosted"):
            self.assertNotIn(interdit, workflow)
        self.assertIn("contents: read", workflow)
        self.assertIn("persist-credentials: false", workflow)
        actions = re.findall(r"uses: (\S+)", workflow)
        self.assertEqual(len(actions), 2)
        for action in actions:
            self.assertRegex(action, r"^actions/(checkout|setup-python)@[a-f0-9]{40}$")
        self.assertIn("unittest discover -s tests", workflow)
        self.assertIn("env -i HOME=", workflow)
