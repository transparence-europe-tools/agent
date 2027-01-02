"""Serveur MCP local sur entrée et sortie standard. Lancer avec python3 -ISB."""
import json
from pathlib import Path
import sys

RACINE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(RACINE))

from agent import mission, privacy, rapports
from agent.vigilance import lire_json

PROTOCOLES = ("2025-11-25", "2025-06-18")
LIMITE_LIGNE = 131_072
LIMITE_TEXTE = 16_000
LIMITE_ENTIER = 2**53 - 1  # Interopérable avec les clients JSON en JavaScript.
REFERENCES = {"methode": "methode.md", "sources": "sources.md", "format": "format.md"}


def analyser_mission(texte):
    if not isinstance(texte, str) or len(texte) > LIMITE_TEXTE or "@" in texte:
        raise ValueError
    doc = mission.lire(texte)
    if any(privacy.nom_url(url) for url in doc["sources"]):
        raise ValueError
    for ligne in texte.splitlines():
        # Sur les cartes, la première ligne contient souvent un acronyme isolé.
        if doc["carte"] and ligne.strip() == doc.get("projet"):
            ligne = "Projet : " + ligne
        if privacy.possible_name(ligne):
            raise ValueError
    # Ne jamais exposer les identifiants libres, les liens, les montants annoncés
    # ou les consignes. Les champs absents ne valent pas zéro.
    resume = mission.resume(doc)
    return {
        "type": resume["type"], "programme": resume["programme"],
        "nombre_sources": resume["sources"], "en_cours": resume["en_cours"],
        "champs_annonces": sorted(resume["chiffres"]),
        "signalement_joint": bool(doc["initial"]),
        "limite": "Lecture de la copie fournie. Les sources et les montants restent à vérifier.",
    }


def comparer_montants(initial_centimes, final_centimes):
    if any(type(v) is not int or v > LIMITE_ENTIER for v in (initial_centimes, final_centimes)):
        raise ValueError
    calcul = rapports.variation(initial_centimes, final_centimes)
    dixiemes = calcul["variation_dixiemes"]
    entier, fraction = divmod(abs(dixiemes), 10)
    return {
        "ecart_centimes": calcul["ecart"],
        "variation_pourcent": f"{'-' if dixiemes < 0 else ''}{entier}.{fraction}",
        "limite": "Calcul sur deux montants fournis. Aucun paiement ni manquement établi.",
    }


def lire_reference(nom):
    if not isinstance(nom, str) or nom not in REFERENCES:
        raise ValueError
    chemin = RACINE / "agent" / "references" / REFERENCES[nom]
    if chemin.resolve() != chemin or not chemin.is_file() or chemin.stat().st_nlink != 1:
        raise ValueError
    with chemin.open("rb") as fichier:
        donnees = fichier.read(65_537)
    if not donnees.strip() or len(donnees) > 65_536:
        raise ValueError
    return donnees.decode("utf-8")


# Chaque fonction est inscrite explicitement. Les arguments, y compris leurs
# types et bornes, sont contrôlés localement même si le client ignore le schéma.
OUTILS = {
    "analyser_mission": (
        analyser_mission, "Analyser une copie française anonymisée de mission, sans ouvrir ses liens.",
        {"texte": {"type": "string", "minLength": 1, "maxLength": LIMITE_TEXTE}},
        "Fournir une seule mission anonymisée avec identifiant et type non ambigu."),
    "comparer_montants": (
        comparer_montants, "Comparer deux montants de même périmètre en centimes d’euro. Écart final moins initial.",
        {"initial_centimes": {"type": "integer", "minimum": 1, "maximum": LIMITE_ENTIER},
         "final_centimes": {"type": "integer", "minimum": 0, "maximum": LIMITE_ENTIER}},
        "Fournir deux entiers en centimes, avec une base positive. Un montant absent reste inconnu."),
    "lire_reference": (
        lire_reference, "Lire la méthode, le guide des sources ou le format de réponse du kit.",
        {"nom": {"type": "string", "enum": list(REFERENCES)}},
        "Sélectionner methode, sources ou format dans une copie complète du kit."),
}


def outils():
    return [
        {"name": nom, "description": description,
         "inputSchema": {"type": "object", "properties": champs,
                         "required": list(champs), "additionalProperties": False},
         "annotations": {"readOnlyHint": True, "destructiveHint": False,
                         "idempotentHint": True, "openWorldHint": False}}
        for nom, (_, description, champs, _) in OUTILS.items()
    ]


def appeler(nom, args):
    fonction, _, champs, aide = OUTILS[nom]
    try:
        if args.keys() != champs.keys():
            raise ValueError
        resultat = fonction(**args)
    except (ValueError, OSError, RuntimeError, OverflowError):
        return {"isError": True, "content": [{"type": "text", "text": aide}]}
    if isinstance(resultat, str):
        return {"content": [{"type": "text", "text": resultat}]}
    return {"structuredContent": resultat, "content": [
        {"type": "text", "text": json.dumps(resultat, ensure_ascii=False)}]}


def erreur(identifiant, code, message):
    return {"jsonrpc": "2.0", "id": identifiant, "error": {"code": code, "message": message}}


class Session:
    """Aucun état de dossier. Seule la phase d'initialisation est mémorisée."""

    def __init__(self):
        self.initialisee = False
        self.prete = False

    def traiter(self, requete):
        if not isinstance(requete, dict) or requete.get("jsonrpc") != "2.0":
            return erreur(None, -32600, "Requête invalide.")
        methode = requete.get("method")
        params = requete.get("params", {})
        if not isinstance(methode, str):
            return erreur(None, -32600, "Méthode manquante.")
        if "id" not in requete:
            if methode == "notifications/initialized" and self.initialisee and isinstance(params, dict):
                self.prete = True
            return None
        identifiant = requete["id"]
        if type(identifiant) not in (str, int):
            return erreur(None, -32600, "Identifiant de requête invalide.")
        reponse = {"jsonrpc": "2.0", "id": identifiant}
        invalide = erreur(identifiant, -32602, "Paramètres invalides.")
        if not isinstance(params, dict) or not isinstance(params.get("_meta", {}), dict):
            return invalide
        if methode == "initialize":
            version = params.get("protocolVersion")
            client = params.get("clientInfo")
            if (self.initialisee or not isinstance(version, str) or not isinstance(client, dict)
                    or not all(isinstance(client.get(k), str) for k in ("name", "version"))
                    or not isinstance(params.get("capabilities"), dict)):
                return invalide
            self.initialisee = True
            resultat = {"protocolVersion": version if version in PROTOCOLES else PROTOCOLES[0],
                        "capabilities": {"tools": {"listChanged": False}},
                        "serverInfo": {"name": "transparence-europe", "version": "1.0.0"}}
        elif methode == "ping":
            resultat = {}
        elif not self.prete:
            return erreur(identifiant, -32002, "Initialisation requise.")
        elif methode == "tools/list":
            if params.get("cursor") is not None:
                return invalide
            resultat = {"tools": outils()}
        elif methode == "tools/call":
            nom = params.get("name")
            args = params.get("arguments", {})
            if (not isinstance(nom, str) or nom not in OUTILS or not isinstance(args, dict)
                    or params.keys() - {"name", "arguments", "_meta"}):
                return invalide
            resultat = appeler(nom, args)
        else:
            return erreur(identifiant, -32601, "Méthode inconnue.")
        return {**reponse, "result": resultat}


def servir(entree, sortie):
    session = Session()
    while ligne := entree.readline(LIMITE_LIGNE + 1):
        if len(ligne) > LIMITE_LIGNE:
            while ligne and not ligne.endswith(b"\n"):
                ligne = entree.readline(LIMITE_LIGNE + 1)
            reponse = erreur(None, -32600, "Message trop volumineux.")
        else:
            try:
                requete = lire_json(ligne)
            except ValueError:
                reponse = erreur(None, -32700, "Message JSON illisible.")
            else:
                reponse = session.traiter(requete)
        if reponse is not None:
            sortie.write(json.dumps(reponse, allow_nan=False).encode("ascii") + b"\n")
            sortie.flush()


if __name__ == "__main__":
    servir(sys.stdin.buffer, sys.stdout.buffer)
