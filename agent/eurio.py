"""Deux lectures EURIO ciblées. Aucune URL, clause ou variable fournie par le modèle."""
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
import re

if __package__:
    from . import cordis_http
    from . import te
    from .vigilance import empreinte, lire_json
else:
    import cordis_http
    import te
    from vigilance import empreinte, lire_json

# Pas de jointure entre les montants du projet et les rôles. Le type de l'organisation
# est facultatif pour garder la trace des rôles dont la ressource n'est pas décrite.
_PROJET = """?p a e:Project ; e:identifier ?id .
 OPTIONAL { ?p e:title ?titre }
 OPTIONAL { ?p e:startDate ?debut }
 OPTIONAL { ?p e:endDate ?fin }
 OPTIONAL { ?p e:hasTotalCost ?c . ?c e:value ?cout . OPTIONAL { ?c e:currency ?deviseCout } }
 OPTIONAL { ?p (e:isFundedBy|^e:funds) ?subvention .
   OPTIONAL { ?subvention e:hasFundingAmount ?m . ?m e:value ?aide . OPTIONAL { ?m e:currency ?deviseAide } }
 }"""
# Le rôle reste visible si une part ne peut être reliée à la subvention du projet.
# Les deux sens des relations sont ceux de l’ontologie EURIO.
_ROLES = """?p a e:Project ; e:identifier ?id .
 ?p (e:hasInvolvedParty|^e:isInvolvedIn|
     (e:isFundedBy|^e:funds)/(e:hasBeneficiary|^e:isBeneficiaryOf)|
     (e:isFundedBy|^e:funds)/(e:hasPayment|^e:isPaymentOf)/(e:hasRecipient|^e:isRecipientOf)) ?role .
 ?role a e:OrganisationRole .
 FILTER NOT EXISTS { ?role a e:PersonRole }
 OPTIONAL { ?role e:roleLabel ?fonction }
 OPTIONAL {
   ?role (e:isRoleOf|^e:hasRole) ?organisme .
   FILTER NOT EXISTS { ?organisme a e:Person }
   OPTIONAL { ?organisme e:identifier ?refOrg }
 }
 OPTIONAL {
   ?p (e:isFundedBy|^e:funds)/(e:hasPayment|^e:isPaymentOf) ?part .
   ?role (e:isRecipientOf|^e:hasRecipient) ?part .
   OPTIONAL { ?part e:hasPaymentAmount ?montant .
     OPTIONAL { ?montant e:value ?valeur }
     OPTIONAL { ?montant e:currency ?devise }
   }
 }"""
_MODELES = {
    "projet": ("id p titre debut fin cout deviseCout subvention aide deviseAide", _PROJET, 8),
    "roles": ("id p role fonction organisme refOrg part montant valeur devise", _ROLES, 201),
}
_RESSOURCES = {"p": "projects", "subvention": "grants", "role": "organisationroles",
                "organisme": "organisations", "part": "grantpayments", "montant": "monetaryamounts"}
_UUID = r"[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}"
_DEVISES = {"cout": "deviseCout", "aide": "deviseAide", "valeur": "devise"}
_XSD = "http://www.w3.org/2001/XMLSchema#"
_SCHEMA = 1
DUREE = timedelta(hours=24)


def maintenant():
    return datetime.now(timezone.utc)


def requete(pid, type_):
    te.require(type(pid) is str and type(type_) is str and type_ in _MODELES,
               "Identifiant ou modèle EURIO invalide.")
    te.identifier(pid)
    champs, motif, limite = _MODELES[type_]
    selection = " ".join("?" + k for k in champs.split())
    return ('PREFIX e: <http://data.europa.eu/s66#>\n'
            f'SELECT DISTINCT {selection}\nWHERE {{\n VALUES ?id {{ "{pid}" }}\n {motif}\n}}\n'
            f'LIMIT {limite}\n')


def autorisee(texte):
    """Seuls deux SELECT générés par le kit peuvent atteindre le transport HTTP."""
    if type(texte) is not str or len(texte) > 4096:
        return False
    m = re.search(r'VALUES [?]id [{] "([0-9]{5,12})" [}]', texte)
    return bool(m and any(texte == requete(m[1], cle) for cle in _MODELES))


def fonction(texte):
    return {"coordinator": "coordinator", "participant": "participant",
            "thirdParty": "thirdParty", "third party": "thirdParty"}.get(texte)


def _champ(k, cellule):
    te.require(isinstance(cellule, dict) and "type" in cellule and "value" in cellule,
               "Cellule EURIO illisible.")
    valeur = cellule["value"]
    te.require(isinstance(valeur, str) and len(valeur) <= 4096, "Valeur invalide.")
    if k in _RESSOURCES:
        te.require(cellule["type"] == "uri", "URI EURIO attendue.")
        return valeur
    te.require(cellule["type"] in ("literal", "typed-literal"), "Littéral attendu.")
    types = ("string",)
    if k in _DEVISES:
        types = ("decimal", "integer")
    if k in ("debut", "fin"):
        types = ("date",)
    te.require(cellule.get("datatype") in (None, *(_XSD + t for t in types)), "Type EURIO imprévu.")
    if k == "titre":
        return empreinte(valeur)
    if k == "refOrg":
        return empreinte(valeur) if re.fullmatch(r"[0-9]{9}", valeur) else None
    if k == "fonction":
        return fonction(valeur)
    if k in _DEVISES:
        te.require(re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", valeur), "Montant EURIO invalide.")
        return te.amount(valeur)
    return valeur


def _valider(pid, type_, ligne):
    # Même liste blanche sur le réseau et à la relecture du cache local.
    permis = {k + "_sha256" if k in ("refOrg", "titre") else k for k in _MODELES[type_][0].split()}
    te.require(isinstance(ligne, dict) and set(ligne) <= permis and ligne.get("id") == pid
               and ligne.get("p") and (type_ != "roles" or ligne.get("role")), "Périmètre EURIO incorrect.")
    for k, valeur in ligne.items():
        if k in _RESSOURCES:
            racine = "http://data.europa.eu/s66/resource/" + _RESSOURCES[k] + "/"
            te.require(re.fullmatch(re.escape(racine) + _UUID, valeur), "URI EURIO imprévue.")
        elif k in _DEVISES:
            te.require(type(valeur) is int and 0 <= valeur < 10**25
                       and ligne.get(_DEVISES[k]) == "EUR", "Montant ou devise EURIO inconnu.")
        elif k in _DEVISES.values():
            te.require(valeur == "EUR", "Devise différente de l’euro.")
        elif k in ("debut", "fin"):
            te.require(date.fromisoformat(valeur).isoformat() == valeur, "Date EURIO non reconnue.")
        elif k.endswith("_sha256"):
            te.require(valeur is None or re.fullmatch(r"[a-f0-9]{64}", valeur), "Empreinte invalide.")
        elif k == "fonction":
            te.require(valeur is None or fonction(valeur) == valeur, "Rôle imprévu.")


def decoder(pid, type_, corps):
    """Projection minimale. Les textes libres et les identifiants métier restent hors des preuves."""
    te.require(type(corps) is bytes and type(type_) is str and type_ in _MODELES,
               "Format EURIO inattendu.")
    doc = lire_json(corps)
    champs, _, limite = _MODELES[type_]
    te.require(isinstance(doc, dict) and isinstance(doc.get("head"), dict)
               and isinstance(doc.get("results"), dict), "Résultat EURIO illisible.")
    entete = doc["head"].get("vars")
    bindings = doc["results"].get("bindings")
    if (doc.get("partial") is True or doc["results"].get("partial") is True
            or isinstance(bindings, list) and len(bindings) >= limite):
        raise cordis_http.Indisponible("Résultat partiel.")
    te.require(set(doc) == {"head", "results"} and set(doc["head"]) <= {"vars", "link"}
               and set(doc["results"]) <= {"bindings", "distinct", "ordered"}
               and isinstance(entete, list) and all(type(v) is str for v in entete)
               and sorted(entete) == sorted(champs.split())
               and isinstance(bindings, list) and len(bindings) < limite,
               "Réponse partielle ou format EURIO inattendu.")
    lignes = []
    for binding in bindings:
        te.require(isinstance(binding, dict) and set(binding) <= set(entete), "Champs EURIO imprévus.")
        ligne = {k: _champ(k, v) for k, v in binding.items()}
        for cle in ("titre", "refOrg"):
            if cle in ligne:
                ligne[cle + "_sha256"] = ligne.pop(cle)
        # Ne jamais comparer un nombre sans unité à un montant en euros.
        for cle, devise in _DEVISES.items():
            if devise not in ligne:
                ligne.pop(cle, None)
        _valider(pid, type_, ligne)
        if ligne not in lignes:
            lignes.append(ligne)
    return lignes


def _empreinte(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _relire(cache, signature, instant):
    te.require(cache.is_file() and cache.stat().st_size <= 2_000_000, "Cache illisible.")
    doc = lire_json(cache.read_bytes())
    if doc == {"etat": "actualisation interrompue"}:
        raise cordis_http.Indisponible("Actualisation interrompue.")
    lot = doc["observations"]
    te.require(doc["signature"] == signature and doc["sha256"] == _empreinte(lot)
               and set(lot) == set(_MODELES), "Cache incohérent.")
    for cle, lecture in lot.items():
        champs = {"url", "requete", "methode", "tentative_utc", "limite", "consultation_utc", "sha256", "lignes"}
        te.require(set(lecture) == champs and lecture["requete"] == signature["requetes"][cle]
                   and lecture["url"] == cordis_http.ENDPOINT and lecture["methode"] == "GET"
                   and re.fullmatch(r"[a-f0-9]{64}", lecture["sha256"]), "Cache incohérent.")
        debut, fin = (datetime.fromisoformat(lecture[k]) for k in ("tentative_utc", "consultation_utc"))
        te.require(debut.isoformat() == lecture["tentative_utc"] and fin.isoformat() == lecture["consultation_utc"]
                   and debut.utcoffset() == fin.utcoffset() == timedelta(0)
                   and debut <= fin <= instant, "Horodatages du cache incohérents.")
        if debut <= instant - DUREE:
            raise cordis_http.Indisponible("Cache périmé.")
        lignes = lecture["lignes"]
        te.require(isinstance(lignes, list) and 0 < len(lignes) < lecture["limite"] == _MODELES[cle][2]
                   and (cle == "roles" or len(lignes) == 1), "Cache incomplet.")
        for ligne in lignes:
            _valider(signature["id"], cle, ligne)
    return lot


def consulter(pid, dossier, actualiser, avertissements):
    """Cache du couple de lectures uniquement. Aucun repli sur une ancienne réponse."""
    signature = {"id": pid, "schema": _SCHEMA, "url": cordis_http.ENDPOINT,
                 "requetes": {k: requete(pid, k) for k in _MODELES}}
    cache = dossier / ("cache-" + _empreinte(signature) + ".json")
    te.require(not cache.is_symlink(), "Lien de cache refusé.")
    debut = maintenant()
    if cache.exists() and not actualiser:
        try:
            return _relire(cache, signature, debut), "cache", None
        except cordis_http.Indisponible:
            avertissements.add("Cache SPARQL périmé ou actualisation interrompue. Nouvelle lecture sur demande.")
            return {}, "cache", None
        except (OSError, ValueError, TypeError, AttributeError, KeyError, OverflowError):
            return {}, "cache", "Cache SPARQL illisible ou incohérent."

    if actualiser and cache.exists():
        # Un échec de rafraîchissement ne doit pas réactiver le résultat précédent.
        te.dump(cache, {"etat": "actualisation interrompue"})
    lot = {}
    for cle, texte in signature["requetes"].items():
        lecture = {"url": cordis_http.ENDPOINT, "requete": texte, "methode": "GET",
                   "tentative_utc": maintenant().isoformat(), "limite": _MODELES[cle][2]}
        lot[cle] = lecture
        try:
            corps = cordis_http.lire(texte)
            lecture.update(consultation_utc=maintenant().isoformat(), sha256=sha256(corps).hexdigest())
            lecture["lignes"] = decoder(pid, cle, corps)
        except (cordis_http.Indisponible, OSError):
            avertissements.add("SPARQL indisponible ou réponse partielle pour " + cle)
            return lot, "direct", None
        except (ValueError, TypeError, AttributeError, KeyError, OverflowError):
            return lot, "direct", "Réponse SPARQL invalide ou incompatible."
        if not lecture["lignes"]:
            avertissements.add("Aucune donnée SPARQL pour " + cle)
            return lot, "direct", None
        if cle == "projet" and len(lecture["lignes"]) != 1:
            return lot, "direct", "Plusieurs observations de projet ou de subvention à vérifier."
    te.dump(cache, {"signature": signature, "observations": lot, "sha256": _empreinte(lot)})
    return lot, "direct", None
