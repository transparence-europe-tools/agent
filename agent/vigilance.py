"""Contrôles locaux du relevé du kit. Voir docs/ecarts-vigilance.md pour les écarts amont."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


def require_python(lib=hashlib):
    if not callable(getattr(lib, "file_digest", None)):
        raise ValueError("Python 3.11 ou supérieur requis pour les empreintes.")


def ratio(a: int, b: int, scale: int = 100) -> int:
    """Quotient à échelle entière. Les demi-unités s'éloignent de zéro."""
    if not b:
        raise ValueError("Dénominateur nul.")
    q, r = divmod(abs(a) * scale, abs(b))
    return (-1 if (a < 0) != (b < 0) else 1) * (q + (2 * r >= abs(b)))


@dataclass(frozen=True)
class Regles:
    """Schéma interne de l'adaptateur Horizon. Ne jamais le lire depuis les exports."""
    revision: str = "1.7.11"
    encodage: str = "utf-8-sig"
    partenaires: tuple = ("projectID", "netEcContribution")
    calculs: tuple = ("somme", "ratio", "ecart")
    regime_ecart: Optional[str] = "centime exact"
    cardinalite: tuple = (1, 1)
    forme: str = r"[0-9]+(?:[.,][0-9]+)?"
    question: str = "Le plafond correspond-il aux contributions nettes ?"
    prefixe: str = "organisme-"

    def valider(self):
        if not {"somme", "ratio"} <= set(self.calculs) <= {"somme", "ratio", "ecart"}:
            raise ValueError("Calculs non pris en charge.")
        if "ecart" in self.calculs and self.regime_ecart != "centime exact":
            raise ValueError("Régime de comparaison absent ou inconnu.")
        if self.encodage != "utf-8-sig":
            raise ValueError("Encodage CORDIS inconnu.")
        if self.partenaires[:1] != ("projectID",) or "netEcContribution" not in self.partenaires:
            raise ValueError("Colonne nette obligatoire dans le schéma.")

    def montant(self, raw, parse):
        value = parse(raw)
        if value is None:
            return None
        if raw.strip().startswith("-"):
            raise ValueError("Montant CORDIS négatif à vérifier.")
        if not re.fullmatch(self.forme, raw.strip()):
            raise ValueError("Forme monétaire CORDIS non reconnue.")
        return value


HORIZON = Regles()


def empreinte(texte):
    return hashlib.sha256(texte.strip().encode("utf-8")).hexdigest() if texte.strip() else None


def verifier_cordis(c):
    """Rejouer les opérations depuis les opérandes, avant l'usage d'un extrait."""
    valeurs = [p["net"] for p in c["organismes"]]
    plafond, cout = c["plafond"], c["cout"]
    if any(v is not None and (type(v) is not int or v < 0) for v in [*valeurs, plafond, cout]):
        raise ValueError("Opérande CORDIS invalide.")
    total = sum(valeurs) if valeurs and None not in valeurs else None
    ecart = plafond - total if None not in (plafond, total) else None
    part = ratio(plafond, cout) if cout and plafond is not None else None
    for champ, attendu in (("net", total), ("ecart", ecart), ("ratio_centiemes", part)):
        if type(c[champ]) is not type(attendu) or c[champ] != attendu:
            raise ValueError("Calcul CORDIS incohérent pour " + champ)


def _profondeur(obj, niveau=0):
    if niveau > 64:
        raise ValueError("Profondeur JSON excessive.")
    if isinstance(obj, (dict, list)):
        for v in obj.values() if isinstance(obj, dict) else obj:
            _profondeur(v, niveau + 1)


def lire_json(octets):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("Clé JSON en double.")
        return obj

    try:
        obj = json.loads(octets.decode("utf-8-sig"), object_pairs_hook=unique)
    except UnicodeError as exc:
        raise ValueError("JSON illisible en UTF-8.") from exc
    except RecursionError as exc:
        raise ValueError("Profondeur JSON excessive.") from exc
    _profondeur(obj)
    return obj


def _question(claim):
    variantes = ("question visée", "question_visee", "question")
    valeurs = [claim[k] for k in variantes if k in claim]
    if not valeurs or not all(isinstance(v, str) and v.strip() for v in valeurs):
        raise ValueError("Question absente ou illisible.")
    # Ne jamais écraser une seconde valeur contradictoire.
    reste = {k: v for k, v in claim.items()
             if k != "id" and (k not in variantes or v != valeurs[0])}
    return valeurs[0], reste


def _index(entries, champ):
    resultat = {}
    for item in entries:
        cle = item.get(champ)
        if not isinstance(cle, str) or not cle or cle in resultat:
            raise ValueError("Identifiant absent ou dupliqué dans " + champ)
        resultat[cle] = item
    return resultat


def _references(doc):
    """Les identifiants des affirmations sont locaux à chaque compte rendu."""
    ids = {}
    claims = {}
    for ident, claim in _index(doc.get("claims", []), "id").items():
        cle, contenu = _question(claim)
        if cle in claims:
            raise ValueError("Question ambiguë dans les affirmations.")
        ids[ident] = cle
        claims[cle] = contenu
    hypotheses = []
    for h in doc.get("hypotheses", []):
        try:
            h = dict(h, claim_id=ids[h["claim_id"]])
            for champ in ("arguments_for", "arguments_against"):
                if champ in h:
                    h[champ] = [ids[ref] for ref in h[champ]]
        except (TypeError, KeyError) as exc:
            raise ValueError("Référence d’hypothèse introuvable.") from exc
        hypotheses.append(h)
    return claims, hypotheses


def verifier(doc):
    _profondeur(doc)
    if "cordis" in doc:
        verifier_cordis(doc["cordis"])
    claims, _ = _references(doc)
    return "Affirmations présentes" if claims else "Aucune affirmation"


def _vue(doc):
    _profondeur(doc)
    vue = dict(doc)
    if "cordis" in vue:
        c = dict(vue["cordis"])
        c["organismes"] = _index(c["organismes"], "cle")
        vue["cordis"] = c
    if "claims" in doc or "hypotheses" in doc:
        vue["claims"], vue["hypotheses"] = _references(doc)
    return vue


def _instant_utc(value):
    if not isinstance(value, str) or not value.endswith(("Z", "+00:00")):
        return False
    try:
        return datetime.fromisoformat(value).utcoffset() is not None
    except ValueError:
        return False


def comparer(a, b, *, strict=False):
    """Chemins JSON différents, sans désigner une version de référence.

    Seule une paire d'instants UTC d'extraction peut être ignorée. Les empreintes,
    dates de consultation, dates de projet et dates absentes restent comparées.
    """
    differences = []

    def parcourir(x, y, chemin):
        if not strict and chemin == "/provenance/date_extraction_utc" and _instant_utc(x) and _instant_utc(y):
            return
        if type(x) is not type(y):
            differences.append(chemin)
        elif isinstance(x, dict):
            for key in sorted(x.keys() | y.keys()):
                path = chemin + "/" + key.replace("~", "~0").replace("/", "~1")
                if key in x and key in y:
                    parcourir(x[key], y[key], path)
                else:
                    differences.append(path)
        elif isinstance(x, list):
            for i in range(max(len(x), len(y))):
                path = chemin + "/" + str(i)
                if i < min(len(x), len(y)):
                    parcourir(x[i], y[i], path)
                else:
                    differences.append(path)
        elif x != y:
            differences.append(chemin)

    if strict:
        _profondeur(a)
        _profondeur(b)
    else:
        a, b = _vue(a), _vue(b)
    parcourir(a, b, "")
    return differences
