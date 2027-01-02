"""Instruction facultative depuis une copie du site. Aucune connexion à la plateforme."""
from datetime import date
from hashlib import sha256
import zipfile

if __package__:
    from . import cordis_fiche
    from . import cordis_sparql
    from . import exports_ue
    from . import resultats_cordis
    from . import te
else:
    import cordis_fiche
    import cordis_sparql
    import exports_ue
    import resultats_cordis
    import te


def _date(valeur):
    try:
        return date.fromisoformat(valeur.strip()).isoformat()
    except (ValueError, AttributeError):
        return None


def _convention(archive, mission):
    pid = te.identifier(mission["id"])
    with zipfile.ZipFile(archive["path"]) as z:
        projets = list(te.from_zip(z, "project.csv", ("id",), pid))
    te.require(len(projets) == 1, "Convention absente ou ambiguë dans le ZIP.")
    _, projet = projets[0]
    te.require(projet.get("frameworkProgramme", "").strip() == "HORIZON",
               "Programme différent ou inconnu. Cette collecte est limitée à Horizon Europe.")
    sigle = projet.get("acronym", "").strip()
    if mission.get("projet"):
        te.require(sigle.casefold() == mission["projet"].strip().casefold(),
                   "Acronyme différent ou absent dans le ZIP. Vérifier la mission.")
    return _date(projet.get("ecSignatureDate")), _date(projet.get("terminationDate"))


def _exact(pid, fichier):
    with fichier.open(encoding="utf-8-sig", newline="") as f:
        return any(r["Project ID"].strip() == pid for _, r in te.rows(f, ",", ("Project ID",)))


def _finances(cache, pid, signature, echecs):
    if not signature:
        echecs.append("Date de signature inconnue")
        return {}
    an = int(signature[:4])
    fichiers = {}
    for millesime in (an, an - 1, an + 1):
        annee = str(millesime)
        try:
            fichiers[annee] = exports_ue.fts(cache, annee)
        except ValueError:
            echecs.append(f"Export financier {annee} non vérifié")
            continue
        if millesime == an and _exact(pid, fichiers[annee]["path"]):
            break
    return fichiers


def _diagnostic(data, pid, archive, sparql, lire_fiche):
    if sparql:
        return cordis_sparql.comparer(data, pid, archive, actualiser=True, calendrier=True, lire_fiche=lire_fiche)
    # Le rapprochement des nets reste indépendant de l'autorisation SPARQL.
    limites = set()
    fichier = cordis_sparql._export(pid, archive, limites)
    fiche = {"url": f"https://cordis.europa.eu/project/id/{pid}/fr"}
    if lire_fiche:
        cordis_fiche.controler(pid, fiche, fichier, limites, calendrier=True)
    else:
        limites.add("Fiche non consultée, contributions nettes à vérifier")
    return dict(fiche=fiche, zip=fichier, limites=sorted(limites), avertissements=[],
                eurio={}, origine="désactivé", remise_autorisee=False)


def collecter(data, mission, modele, sparql, *, archive_locale=None, consultation=None, empreinte=None,
              lire_fiche=False):
    """Après le contrôle des doublons. Jamais d'URL fournie par la mission."""
    pid = te.identifier(mission["id"])
    te.require(mission["programme"] in (None, "Horizon Europe", "HORIZON"),
               "Seules les missions Horizon Europe sont prises en charge.")
    cache = data / ".exports-ue"
    te.require(type(lire_fiche) is bool, "Autorisation de lecture de la fiche invalide.")
    archive = exports_ue.cordis(cache, archive_locale=archive_locale, consultation=consultation, empreinte=empreinte)
    signature, resiliation = _convention(archive, mission)
    echecs = []
    try:
        catalogue_ue = exports_ue.catalogue_horizon()
    except ValueError:
        catalogue_ue = None
        echecs.append("Distribution du ZIP non recoupée sur le catalogue européen")
    if not lire_fiche:
        echecs.append("Fiche et résultats non consultés, à vérifier manuellement")
    diag = _diagnostic(data, pid, archive["path"], sparql, lire_fiche)
    te.require(diag["zip"]["sha256"] == archive["sha256"], "ZIP modifié pendant le contrôle.")
    calendrier = diag["fiche"].get("calendrier", {})
    jour = calendrier.get("signature")
    if jour and signature and jour != signature:
        echecs.append("Dates de signature contradictoires")
        fichiers = {}
    else:
        fichiers = _finances(cache, pid, signature or jour, echecs)
    if calendrier.get("resiliation") and calendrier["resiliation"] != resiliation:
        echecs.append("Date de résiliation à rapprocher")
    if resiliation and diag["zip"]["project.csv"]["statut"] != "TERMINATED":
        echecs.append("Résiliation et statut à rapprocher")
    try:
        catalogue = exports_ue.page_fts(fichiers)
    except ValueError:
        catalogue = None
        echecs.append("Catalogue financier indisponible")
    paires = [annee + "=" + str(info["path"]) for annee, info in fichiers.items()]
    objet = te.analyse(pid, archive["path"], paires, modele, collecte=True)
    for source, lecture in zip(objet["sources"], [archive, *fichiers.values()], strict=True):
        te.require(source["sha256"] == lecture["sha256"] and source["url"] == lecture["url"],
                   "Export modifié entre la collecte et le calcul.")
        source.update(consultation_declaree=lecture["consultation_utc"], origine=lecture["origine"])
    suivi = resultats_cordis.collecter(pid, lire_fiche=lire_fiche)
    for source in suivi["sources"]:
        if source["etat"] == "lu" and source["rubrique"] == "reporting":
            if not source["objectifs"] or not source["jalons"]:
                echecs.append("Objectif ou travaux à documenter manuellement")
        if source["etat"] == "lu" and source["rubrique"] == "results" and not sum(source["categories"].values()):
            echecs.append("Aucun livrable identifié dans le catalogue")
    if any(s["cloture"] for s in suivi["sources"]) and objet["cordis"]["statut"] != "CLOSED":
        echecs.append("Statuts de clôture à rapprocher")
    if mission["pays"] and mission["pays"] != objet["cordis"]["pays"]:
        echecs.append("Pays du coordinateur à vérifier")
    if echecs:
        # Une année inaccessible peut cacher une seconde occurrence du même engagement.
        if any(e.startswith("Export financier") for e in echecs):
            objet["fts"].update(dict.fromkeys(te.LABELS))
            if "piste" in objet["fts"]:
                objet["fts"]["piste"].update(dict.fromkeys(te.LABELS))
                objet["fts"]["piste"]["limites"].append("Couverture annuelle incomplète")
        objet["limites"].append("Contrôles documentaires incomplets ou divergents")
    if diag["limites"]:
        objet["limites"].append("Discordance ou incertitude dans le contrôle des contributions")
    objet["limites"].extend(suivi["limites"])
    objet["collecte"] = dict(signature=signature, resiliation=resiliation, catalogue=catalogue,
                             catalogue_ue=catalogue_ue, lecture_fiche=lire_fiche,
                             echecs=echecs, carte=mission["carte"], en_cours=mission["en_cours"],
                             mission_sha256=sha256(mission["consignes"].encode()).hexdigest())
    objet.update(suivi=suivi, diagnostic=diag, consultation=diag["fiche"].get("consultation_utc"))
    return objet


def bilan(diag):
    nets = [r.get("ecart_avec_net") for r in diag["fiche"].get("organismes", [])]
    lignes = diag.get("beneficiaires", {}).get("comparaisons", [])
    ecarts = [r["ecart_avec_brut"] for r in lignes if r["ecart_avec_brut"] is not None]
    return dict(nets=nets.count(0), compares=len(ecarts), differents=sum(e != 0 for e in ecarts),
                positifs=sum(e for e in ecarts if e > 0), negatifs=sum(e for e in ecarts if e < 0))


def resume(obj):
    """Sortie destinée à Hermès, sans mission brute, texte distant ni chemin de remise."""
    c, f, diag = obj["cordis"], obj["fts"], obj["diagnostic"]
    b = bilan(diag)
    print("Convention", obj["id"], "• signature ZIP", obj["collecte"]["signature"] or "inconnue",
          "• plafond", te.eur(c["plafond"]), "• coût", te.eur(c["cout"]), "• statut", c["statut"])
    nets = (f"Nets concordants {b['nets']} sur {len(c['organismes'])}" if diag["fiche"].get("organismes")
            else "Contributions nettes non recoupées avec la fiche")
    print(nets, "• SPARQL", diag["origine"],
          "• bruts comparés", b["compares"], "• différences", b["differents"])
    if b["differents"]:
        print("Écarts par sens, sans cumul", te.eur(b["positifs"]), "et", te.eur(b["negatifs"]))
    print("Sources locales et distantes", ", ".join(
        s.get("annee", "ZIP") + " " + s["origine"] for s in obj["sources"]),
        "• portail financier", "vérifié" if obj["collecte"]["catalogue"] else "non vérifié")
    print("Années lues", ", ".join(f["par_annee"]) or "aucune", "• révisé", te.eur(f["revise"]),
          "• consommé", te.eur(f["consomme"]), "• paiements définitifs inconnus")
    if p := f.get("piste"):
        print("Piste indicative", p["annee"] or "sans année unique", "•", p["lignes"], "lignes •", len(p["references"]),
              "références • rapprochement", p["corroboration"], "• révisé", te.eur(p["revise"]),
              "• consommation", te.eur(p["consomme"]))
        if p["revise"] is not None and c["plafond"] is not None:
            print("Révisé indicatif moins plafond", te.eur(p["revise"] - c["plafond"]),
                  "• références", ", ".join(sorted(p["references"])[:10]))
    for msg in (*obj["collecte"]["echecs"], *diag["limites"], *diag["avertissements"]):
        print("À examiner •", msg)
    for ligne in resultats_cordis.lignes(obj["suivi"], {s["url"]: 2 for s in obj["suivi"]["sources"]}):
        print(ligne)


def piste_texte(piste, cite):
    """Aucune de ces valeurs ne remplit les champs officiels du site."""
    if not piste:
        return ""
    if piste["revise"] is None:
        return f"{cite} Piste ambiguë. Aucun total indicatif retenu."
    refs = sorted(piste["references"])
    codes = ", ".join(refs) if len(", ".join(refs)) <= 70 else ""
    detail = f" ({codes})" if codes else ""
    return (f"{cite} Piste par numéro, sigle et titre en {piste['annee']}, {piste['lignes']} lignes et "
            f"{len(piste['references'])} références distinctes{detail}. Corroboration {piste['corroboration']}. "
            f"Révisé indicatif {te.eur_fts(piste['revise'])}, consommation indicative "
            f"{te.eur_fts(piste['consomme'])}. Attribution à confirmer, paiement final inconnu.")


def presentation(obj):
    """Trois liens v6, avec les sous-pages et chaque CSV dans la fiche de preuve."""
    collecte, diag = obj["collecte"], obj["diagnostic"]
    sources, suivi = obj["sources"], obj["suivi"]
    fiche, catalogue = diag["fiche"], collecte["catalogue"]
    catalogue_ue = collecte.get("catalogue_ue")
    cible = [catalogue_ue["page"] if catalogue_ue else sources[0]["url"], fiche["url"]]
    texte = []
    def notice(n, libelle, sha, instant):
        texte.append(f"[{n}] Nature : {libelle}. Version : empreinte {sha[:16]}. Consulté le {instant[:10]}.")
    nature = "export CORDIS local" if "catalogue_ue" in collecte else "export CORDIS"
    notice(1, nature, sources[0]["sha256"], sources[0]["consultation_declaree"])
    if catalogue_ue:
        texte.append("[1] Distribution du catalogue vérifiée le " + catalogue_ue["consultation_utc"][:10] +
                     ". Empreinte calculée localement.")
    elif "catalogue_ue" in collecte:
        texte.append("[1] Distribution non vérifiée au catalogue.")
    numeros = {}
    if fiche.get("sha256") and fiche.get("consultation_utc") and fiche.get("organismes"):
        notice(2, "fiche et onglets du projet", fiche["sha256"], fiche["consultation_utc"])
        numeros = {s["url"]: 2 for s in suivi["sources"]}
        b = bilan(diag)
        nb = len(obj["cordis"]["organismes"])
        texte.append(f"[1], [2] Nets concordants entre fiche et export, {b['nets']} sur {nb}.")
        if diag["origine"] != "désactivé":
            texte.append(f"[1], [2] Diagnostic complémentaire par requête sur le graphe du projet. "
                         f"{b['compares']} bruts comparés sur {nb}, {b['differents']} écarts.")
            if b["differents"]:
                texte.append(f"[1], [2] Écarts du graphe moins export, par sens et sans cumul, "
                             f"{te.eur_fts(b['positifs'])} et {te.eur_fts(b['negatifs'])}. "
                             "Versions et avenants à vérifier.")
            if diag["avertissements"]:
                texte.append("Couverture du graphe à vérifier. Valeurs absentes inconnues.")
    elif collecte.get("lecture_fiche") is False:
        texte.append("[2] Fiche non consultée. Contributions nettes à vérifier.")
    else:
        texte.append("[2] Inaccessible. Aucune donnée retenue.")
    if catalogue:
        cible.append(catalogue["url"])
        notice(3, "portail des exports financiers", catalogue["sha256"], catalogue["consultation_utc"])
    elif len(sources) > 1:
        piste = obj["fts"].get("piste", {})
        annee = piste.get("annee") or next((a for a, refs in obj["fts"]["par_annee"].items() if refs), None)
        retenu = next((s for s in sources[1:] if s["annee"] == annee), sources[1])
        cible.append(retenu["url"])
        notice(3, "export financier", retenu["sha256"], retenu["consultation_declaree"])
        if len(sources) > 2:
            texte.append("[3] Seul le millésime " + retenu["annee"] +
                         " est cité directement. Autres archives détaillées dans la preuve locale.")
    if len(sources) > 1 and catalogue:
        texte.append("[3] Exports consultés " + ", ".join(
            s["annee"] + " le " + s["consultation_declaree"][:10] for s in sources[1:]) + ".")
    signature = collecte["signature"] or "inconnue"
    resiliation = collecte["resiliation"] or "non renseignée"
    texte.append(f"[1] Signature de la convention {signature}. Résiliation {resiliation}.")
    if numeros:
        date_fiche = fiche.get("calendrier", {}).get("signature")
        texte.append("[2] Date de signature sur la fiche " + (date_fiche or "non vérifiée") + ".")
    if "Statuts de clôture à rapprocher" in collecte["echecs"] and numeros:
        texte.append("[1], [2] Statuts de clôture divergents. Vérifier la mise à jour de chaque source.")
    if collecte["echecs"] and collecte["echecs"] != ["Statuts de clôture à rapprocher"]:
        texte.append("Contrôles à reprendre. Voir les limites détaillées dans la preuve locale.")
    return cible, texte, "\n".join(resultats_cordis.lignes(suivi, numeros))
