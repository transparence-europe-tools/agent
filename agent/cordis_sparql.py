"""Diagnostic indépendant du journal, de la validation, de la remise et des dépôts."""
from collections import Counter
import re
from uuid import uuid4

if __package__:
    from . import cordis_fiche
    from . import eurio
    from . import te
    from .vigilance import HORIZON, empreinte, verifier_cordis
else:
    import cordis_fiche
    import eurio
    import te
    from vigilance import HORIZON, empreinte, verifier_cordis


def _export(pid, archive, limites):
    te.require(archive.is_file() and not archive.is_symlink(), "Archive CORDIS locale requise.")
    avant = te.source_etat(archive)
    lignes = []

    def participant(r, extrait):
        # L'id de ligne éventuel et le montant ne sont pas des identifiants d'organisme.
        ids = {r[k].strip() for k in ("organisationID", "organizationID") if r.get(k, "").strip()}
        ref = next(iter(ids)) if len(ids) == 1 else ""
        lignes.append({"lignes": [extrait["ligne_debut"], extrait["ligne"]],
                       "rcn_sha256": cordis_fiche.rcn(r.get("rcn", "").strip()),
                       "refOrg_sha256": empreinte(ref) if re.fullmatch(r"[0-9]{9}", ref) else None,
                       "fonction": eurio.fonction(r.get("role", "").strip()),
                       "ecContribution": HORIZON.montant(r.get("ecContribution", ""), te.amount),
                       "netEcContribution": extrait["net"]})

    c = te.cordis(pid, archive, limites, observer=participant)
    verifier_cordis(c)
    signature = te.digest(archive)
    te.source_stable(archive, avant)
    refs = {r["refOrg_sha256"] for r in lignes}
    identites = bool(lignes) and None not in refs and len(refs) == len(lignes)
    if not identites:
        limites.add("Identifiants des organismes du ZIP incomplets ou ambigus")
    if any(r["ecContribution"] is None or r["netEcContribution"] is None for r in lignes):
        limites.add("Contribution brute ou nette absente du ZIP")
    if any(not r["fonction"] for r in lignes):
        limites.add("Rôle absent ou inconnu dans le ZIP")
    if sum(r["fonction"] == "coordinator" for r in lignes) != 1:
        limites.add("Coordinateur unique non établi")
    return {"origine": "export fourni localement", "origine_authentifiee": False,
            "sha256": signature, "extraction_utc": eurio.maintenant().isoformat(),
            "project.csv": {"lignes": [c["ligne_debut"], c["ligne"]], "titre_sha256": c["titre_sha256"],
                            "debut": c["debut"], "fin": c["fin"], "totalCost": c["cout"],
                            "ecMaxContribution": c["plafond"], "statut": c["statut"]},
            "organization.csv": lignes, "net_total": c["net"] if identites else None}


def _projet(projet, observations, limites, avertissements):
    if len(observations) != 1:
        return {}, None
    observation, = observations
    bilan = {}
    for source, champ in (("titre_sha256", "titre_sha256"), ("debut", "debut"), ("fin", "fin"),
                          ("totalCost", "cout"), ("ecMaxContribution", "aide")):
        a, b = projet[source], observation.get(champ)
        if a in (None, "Indéterminé") or b is None or (champ == "aide" and not observation.get("subvention")):
            etat = "inconnu"
        else:
            etat = "identique" if a == b else "différent"
        bilan[source] = {"champ_eurio": champ, "etat": etat}
        if etat == "différent":
            limites.add(f"Projet • {source} différent")
        elif etat == "inconnu":
            avertissements.add(f"Comparaison SPARQL impossible pour {source}")
    return bilan, observation["p"]


def _delta(valeur, base):
    return None if valeur is None or base is None else valeur - base


def _roles(organisations, roles, projet, limites, avertissements):
    """Un rôle, une organisation et un montant doivent pouvoir être reliés sans ambiguïté."""
    # Un même paiement/identifiant sur plusieurs lignes rend tout le groupe incertain.
    # Ces lignes restent dans les observations, sans être additionnées.
    cles = ("role", "organisme", "refOrg_sha256", "part", "montant")
    frequences = {k: Counter(r.get(k) for r in roles) for k in cles}
    locaux = Counter(r["refOrg_sha256"] for r in organisations)
    index = {}
    for r in roles:
        if r["p"] != projet:
            limites.add("URI de projet différente entre les lectures")
        elif any(r.get(k) and frequences[k][r[k]] > 1 for k in cles):
            limites.add("Rôle, organisme ou montant EURIO ambigu")
        elif not r.get("refOrg_sha256") or not r.get("organisme"):
            avertissements.add("Identifiant d’organisme EURIO inconnu")
        elif locaux[r["refOrg_sha256"]] != 1:
            limites.add("Organisme EURIO sans correspondance unique dans le ZIP")
        else:
            index[r["refOrg_sha256"]] = r

    details = []
    for org in organisations:
        r = index.get(org["refOrg_sha256"])
        info = {"ligne_zip": org["lignes"][0], "role_eurio": None, "montant_eurio": None,
                "ecart_avec_brut": None}
        details.append(info)
        if not r:
            continue
        info["role_eurio"] = r["role"]
        if not r.get("fonction"):
            continue
        if org["fonction"] != r["fonction"]:
            limites.add("Rôle différent entre EURIO et le ZIP")
            continue
        if not r.get("part") or not r.get("montant") or r.get("valeur") is None:
            continue
        brut = org["ecContribution"]
        ecart = _delta(r["valeur"], brut)
        info.update(montant_eurio=r["valeur"], ecart_avec_brut=ecart)
        if ecart:
            limites.add("Montant EURIO différent de la contribution brute")
    compares = sum(ligne["ecart_avec_brut"] is not None for ligne in details)
    if compares < len(organisations):
        avertissements.add(f"Couverture SPARQL incomplète • {compares} bruts comparés sur {len(organisations)}")
    # Évaluer la couverture à partir des seules lignes du ZIP. Un rôle non identifié
    # peut encore représenter un de ces bénéficiaires. Ne jamais déduire un versement.
    sans_lien = [org["netEcContribution"] for org in organisations if org["refOrg_sha256"] not in index]
    total_sans_lien = None
    if locaux and None not in locaux and max(locaux.values()) == 1 and None not in sans_lien:
        total_sans_lien = sum(sans_lien)
    return {"organismes_zip": len(organisations), "roles_eurio": len(frequences["role"]),
            "net_zip_sans_rapprochement": total_sans_lien,
            "identifiants_rapproches": len(index), "bruts_compares": compares, "comparaisons": details,
            "roles_non_rapproches": sorted(set(frequences["role"]) - {r["role"] for r in index.values()})}


def _dossier(data, pid):
    dossier = data
    for segment in (".cordis-sparql", pid):
        dossier = dossier / segment
        dossier.mkdir(mode=0o700, exist_ok=True)
        te.require(not dossier.is_symlink() and not getattr(dossier, "is_junction", lambda: False)(),
                   "Lien dans les preuves SPARQL refusé.")
    return dossier


def comparer(data, pid, archive, consultation=None, actualiser=False, *, calendrier=False, lire_fiche=False):
    te.require(type(lire_fiche) is bool, "Autorisation de lecture de fiche invalide.")
    te.require(type(pid) is str, "Identifiant CORDIS invalide.")
    te.identifier(pid)
    limites = set()
    fiche = {"url": f"https://cordis.europa.eu/project/id/{pid}/fr"}
    te.consultations({"sources": [fiche]}, consultation, [])
    export = _export(pid, archive, limites)
    dossier = _dossier(data, pid)
    avertissements = set()
    if lire_fiche:
        cordis_fiche.controler(pid, fiche, export, limites, calendrier=calendrier)
    else:
        fiche["etat"] = "non consultée"
        avertissements.add("Fiche non consultée • contribution nette non vérifiée sur la fiche")
    lot, origine, erreur = eurio.consulter(pid, dossier, actualiser, avertissements)
    if erreur:
        limites.add(erreur)
    bilan, uri = _projet(export["project.csv"], lot.get("projet", {}).get("lignes", []),
                         limites, avertissements)
    roles = lot.get("roles", {}).get("lignes", [])
    ventilation = _roles(export["organization.csv"], roles, uri, limites, avertissements)
    instant = eurio.maintenant()
    etat = "contrôle partiel" if avertissements else "concordance numérique"
    preuve = {"format": 2, "id": pid, "comparaison_utc": instant.isoformat(),
              "unite": "centime EUR", "fiche": fiche, "zip": export, "origine": origine, "eurio": lot,
              "projet": bilan, "beneficiaires": ventilation, "limites": sorted(limites),
              "avertissements": sorted(avertissements), "etat": "non vérifié" if limites else etat,
              "remise_autorisee": False}
    # Les versions sont indépendantes du cache et de toute référence validable.
    nom = instant.strftime("%Y%m%dT%H%M%S%fZ-") + uuid4().hex + ".json"
    te.dump(dossier / nom, preuve)
    return preuve


def commande(data, args):
    resultat = comparer(data, args.id, args.cordis, args.consulted_at, args.actualiser,
                        lire_fiche=args.lire_fiche)
    print("Diagnostic CORDIS •", resultat["etat"], "•", resultat["origine"])
    print("Fiche officielle", resultat["fiche"]["url"])
    fiche = resultat["fiche"]
    print("Lecture de la fiche", fiche.get("consultation_utc", fiche.get("etat", "inconnue")))
    projet = resultat["zip"]["project.csv"]
    lignes = resultat["eurio"].get("projet", {}).get("lignes", [])
    if resultat["projet"]:
        print("Projet •", " • ".join(libelle + " " + resultat["projet"][champ]["etat"]
              for libelle, champ in (("titre", "titre_sha256"), ("début", "debut"), ("fin", "fin"))))
    for nom, cle, champ in (("Coût", "totalCost", "cout"), ("Contribution UE", "ecMaxContribution", "aide")):
        valeur = lignes[0].get(champ) if len(lignes) == 1 else None
        print(nom, "• ZIP", te.eur(projet[cle]), "• EURIO", te.eur(valeur))
    nets = [o["ecart_avec_net"] for o in fiche.get("organismes", []) if o.get("ecart_avec_net") is not None]
    bilan = resultat["beneficiaires"]
    print("Nets, tiers inclus • ZIP", te.eur(resultat["zip"]["net_total"]), "• fiche", te.eur(fiche.get("net_total")))
    if nets:
        print("Nets concordants ZIP et fiche", nets.count(0), "/", bilan["organismes_zip"])
    else:
        print("Nets par organisme non vérifiés sur la fiche.")
    print("Bruts comparés ZIP et SPARQL", bilan["bruts_compares"], "/", bilan["organismes_zip"],
          "• écarts", sum(bool(r["ecart_avec_brut"]) for r in bilan["comparaisons"]))
    for message in resultat["avertissements"]:
        print("Avertissement •", message)
    print("Engagements et consommation à vérifier dans le FTS de l’UE. Paiements définitifs inconnus.")
    print("Diagnostic complémentaire. Aucune validation ni remise.")
    if resultat["limites"]:
        raise ValueError(" • ".join(resultat["limites"]))
