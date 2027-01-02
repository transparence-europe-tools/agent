"""Client MCP sur flux standard. Les appels sortants et les écritures sont interdits."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

RACINE = Path(__file__).resolve().parents[1]
SERVEUR = RACINE / "serveur_mcp.py"
INITIALISATION = {"protocolVersion": "2025-11-25", "capabilities": {},
                  "clientInfo": {"name": "test", "version": "1"}}
MISSION = "Dossier : 999999901\nType : Première analyse\nPlafond UE : 2500\nProgramme : Horizon Europe"
GARDE = """
import os, runpy, sys

def controler(event, args):
    if event.startswith(("socket.", "subprocess.", "os.system")):
        raise AssertionError("Communication interdite")
    if event == "open":
        path, _, flags = args
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC):
            raise AssertionError("Écriture interdite")
        if any(x in str(path) for x in (".hermes", "te-data", "state.db", "sessions")):
            raise AssertionError("Consultation de profil interdite")

sys.addaudithook(controler)
runpy.run_path(sys.argv[1], run_name="__main__")
"""


def requete(identifiant, methode, **params):
    return {"jsonrpc": "2.0", "method": methode, "params": params, "id": identifiant}


def appel(identifiant, outil, **arguments):
    return requete(identifiant, "tools/call", name=outil, arguments=arguments)


def lignes(*messages):
    return b"".join((m if isinstance(m, bytes) else json.dumps(m).encode()) + b"\n" for m in messages)


def initialiser(version="2025-11-25"):
    return (requete(0, "initialize", **dict(INITIALISATION, protocolVersion=version)),
            {"jsonrpc": "2.0", "method": "notifications/initialized"})


class ServeurLocal(unittest.TestCase):
    def client(self, *messages, serveur=SERVEUR):
        with tempfile.TemporaryDirectory() as home:
            proc = subprocess.run([sys.executable, "-ISB", "-c", GARDE, serveur],
                                  cwd=home, env={"HOME": home, "PATH": os.environ["PATH"]},
                                  input=lignes(*messages), capture_output=True, timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse(proc.stderr)
        return [json.loads(l) for l in proc.stdout.splitlines()]

    def test_protocole_et_negociation(self):
        for version in ("2025-06-18", "2025-11-25", "inconnue"):
            with self.subTest(version=version):
                init, liste, ping = self.client(*initialiser(version), requete(1, "tools/list"),
                                                {"jsonrpc": "2.0", "method": "notifications/cancelled"},
                                                requete("a", "ping"))
                self.assertEqual(init["result"]["protocolVersion"], version if version != "inconnue" else "2025-11-25")
                self.assertEqual(set(init["result"]["capabilities"]), {"tools"})
                self.assertEqual(ping, {"jsonrpc": "2.0", "id": "a", "result": {}})
                outils = liste["result"]["tools"]
                self.assertEqual([o["name"] for o in outils],
                                 ["analyser_mission", "comparer_montants", "lire_reference"])
                for outil in outils:
                    self.assertTrue(outil["annotations"]["readOnlyHint"])
                    self.assertFalse(outil["annotations"]["openWorldHint"])
                    self.assertFalse(outil["inputSchema"]["additionalProperties"])

    def test_cartes_et_missions_sans_texte_libre(self):
        carte = "DEMO\n999999901 · Analyses publiées · 0\nAnalyse en cours"
        _, mission, reprise = self.client(*initialiser(),
                                          appel(1, "analyser_mission", texte=MISSION + "\nNe recopie pas SecretFictif."),
                                          appel(2, "analyser_mission", texte=carte))
        contenu = mission["result"]["structuredContent"]
        self.assertEqual(contenu["type"], "première analyse")
        self.assertEqual(contenu["champs_annonces"], ["plafond"])
        self.assertEqual(json.loads(mission["result"]["content"][0]["text"]), contenu)
        self.assertTrue(reprise["result"]["structuredContent"]["en_cours"])
        for texte in ("999999901", "2500", "SecretFictif", "DEMO"):
            self.assertNotIn(texte, str([mission, reprise]))

    def test_variation_signee_et_arrondi(self):
        _, baisse, hausse = self.client(*initialiser(),
            appel(1, "comparer_montants", initial_centimes=2000, final_centimes=1999),
            appel(2, "comparer_montants", initial_centimes=2000, final_centimes=2100))
        for reponse, cents, taux in ((baisse, -1, "-0.1"), (hausse, 100, "5.0")):
            doc = reponse["result"]["structuredContent"]
            self.assertEqual((doc["ecart_centimes"], doc["variation_pourcent"]), (cents, taux))

    def test_erreurs_controlees(self):
        montants = [{"initial_centimes": x, "final_centimes": 100}
                    for x in (None, 0, -1, True, [], "1", 1.5, 2**53)]
        montants += [{"initial_centimes": 30}, {"initial_centimes": 30, "final_centimes": False}]
        appels = [appel(i, "comparer_montants", **m) for i, m in enumerate(montants, 1)]
        textes = [None, {}, "secretFictif", MISSION + "\nJean Dupont", MISSION + "\n" + "x" * 16000,
                  MISSION + "\nhttps://exemple.invalid/jean-dupont"]
        appels.extend(appel(i, "analyser_mission", texte=t) for i, t in enumerate(textes, 40))
        appels.append(appel(60, "analyser_mission", texte=MISSION, chemin="secretFictif"))
        reponses = self.client(*initialiser(), *appels)[1:]
        self.assertEqual(len(reponses), len(appels))
        for reponse in reponses:
            self.assertTrue(reponse["result"]["isError"])
            self.assertNotIn("secretFictif", str(reponse))
            self.assertNotIn("Dupont", str(reponse))

    def test_absence_de_profil_et_de_commandes_externes(self):
        init, pret = initialiser()
        requetes = [requete(11, "tools/list"), init, requete(12, "tools/list"), pret,
                    requete(13, "resources/read", uri="file:///secretFictif"),
                    appel(14, "deposer"), appel(15, "reserver"),
                    requete(16, "tools/call", name="analyser_mission", arguments=[])]
        messages = self.client(*requetes)
        self.assertEqual([r["error"]["code"] for r in messages if "error" in r],
                         [-32002, -32002, -32601, -32602, -32602, -32602])
        self.assertNotIn("secretFictif", str(messages))

    def test_messages_invalides_ou_trop_gros_puis_reprise(self):
        messages = self.client(*initialiser(), b"?", b'{"x":1,"x":2}', b"[" * 1500 + b"]" * 1500,
                               b"x" * 280000, requete(1, "ping"))
        self.assertEqual([m["error"]["code"] for m in messages[1:-1]], [-32700, -32700, -32700, -32600])
        self.assertEqual(messages[-1]["result"], {})

    def test_references_communes_et_liste_fermee(self):
        _, methode, sources, format_site, chemin, type_invalide = self.client(*initialiser(),
            appel(1, "lire_reference", nom="methode"), appel(2, "lire_reference", nom="sources"),
            appel(3, "lire_reference", nom="format"), appel(4, "lire_reference", nom="../../secretFictif"),
            appel(5, "lire_reference", nom=[]))
        for nom, reponse in (("methode", methode), ("sources", sources), ("format", format_site)):
            attendu = RACINE / "agent" / "references" / (nom + ".md")
            self.assertEqual(reponse["result"]["content"][0]["text"], attendu.read_bytes().decode("utf-8"))
        for message in (chemin, type_invalide):
            self.assertTrue(message["result"]["isError"])
            self.assertNotIn("secretFictif", str(message))

    def test_reference_liee_refusee(self):
        with tempfile.TemporaryDirectory() as d:
            racine = Path(d).resolve()
            copie = racine / SERVEUR.name
            copie.write_bytes(SERVEUR.read_bytes())
            refs = racine / "agent" / "references"
            refs.mkdir(parents=True)
            for src in (RACINE / "agent").glob("*.py"):
                (refs.parent / src.name).write_bytes(src.read_bytes())
            (refs / "sources.md").symlink_to(SERVEUR)
            _, refus = self.client(*initialiser(), appel(1, "lire_reference", nom="sources"), serveur=copie)
            self.assertTrue(refus["result"]["isError"])
