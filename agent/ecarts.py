"""Vue de relecture des contrôles existants, sans décision ni reprise de texte libre."""

# Chaque libellé de sortie est local. Ne jamais interpoler les champs du dossier,
# les noms des organismes, le contenu des pièces ou les messages reçus.
_REGLES = {
    "Sommes": {
        "plafond et somme des nets différents": ("Écart interne CORDIS à expliquer",),
        "montant annoncé différent de l’export": ("Montant annoncé différent de l’export CORDIS",),
        "répartition annoncée différente de l’export": ("Répartition annoncée différente de l’export CORDIS",),
        "contributions brutes différentes": ("Montant EURIO différent de la contribution brute",),
        "nets à rapprocher de la fiche": ("Somme des nets de la fiche à vérifier",
                                          "Contribution nette différente ou inconnue entre fiche et ZIP"),
        "budget différent selon les sources": ("Fiche et ZIP en désaccord sur totalCost",
                                               "Fiche et ZIP en désaccord sur ecMaxContribution",
                                               "Projet • totalCost différent", "Projet • ecMaxContribution différent"),
        "montant inconnu": ("Données CORDIS incomplètes", "Contribution brute ou nette absente du ZIP",
                            "Montant manquant dans le relevé FTS"),
        "engagement révisé et plafond à rapprocher": ("Engagement révisé et plafond à rapprocher",),
        "consommation à examiner": ("Consommation à examiner",),
        "montants budgétaires contradictoires": ("Conflit de montants pour une même référence FTS",
                                                 "Incohérence du relevé FTS hors arrondi à l’euro"),
        "estimations différentes de celles annoncées": (
            "Différence avec les estimations annoncées, contrôler le périmètre.",),
    },
    "Identité": {
        "titre du projet différent": ("Projet • titre_sha256 différent",),
        "titre non comparable": ("Comparaison SPARQL impossible pour titre_sha256",
                                 "Libellé différent ou non comparable au titre et au sigle de la convention"),
        "identifiants à rapprocher": ("Identifiant d'organisme manquant ou répété",
                                      "Identifiants des organismes du ZIP incomplets ou ambigus",
                                      "Les identifiants RCN du ZIP et de la fiche doivent correspondre un à un",
                                      "Identifiant d’organisme EURIO inconnu",
                                      "URI de projet différente entre les lectures",
                                      "Organisme EURIO sans correspondance unique dans le ZIP"),
        "coordination à confirmer": ("Plusieurs coordinateurs à vérifier", "Coordinateur unique non établi",
                                     "Pays du coordinateur à vérifier"),
        "rôle ou rattachement à vérifier": ("Rôle différent entre fiche et ZIP",
                                            "Rôle différent entre EURIO et le ZIP",
                                            "Rôle, organisme ou montant EURIO ambigu",
                                            "Rôle absent ou inconnu dans le ZIP"),
        "référence budgétaire ambiguë": ("Référence budgétaire absente ou invalide",
                                         "Référence budgétaire partagée avec une ligne hors cible"),
        "libellé budgétaire à confirmer": ("Piste textuelle FTS non confirmée",),
    },
    "Dates": {
        "période inconnue": ("Période inconnue",),
        "dates non comparables": ("Comparaison SPARQL impossible pour debut",
                                  "Comparaison SPARQL impossible pour fin"),
        "périodes à rapprocher": ("Période incohérente", "Projet • debut différent", "Projet • fin différent"),
        "signature inconnue": ("Date de signature inconnue",),
        "signatures contradictoires": ("Dates de signature contradictoires",),
        "fin de participation à vérifier": ("Participation terminée à examiner",),
        "clôture ou statut à vérifier": ("Statuts de clôture à rapprocher", "Résiliation et statut à rapprocher",
                                         "Date de résiliation à rapprocher", "Statut à vérifier"),
        "années budgétaires à séparer": ("Plusieurs millésimes FTS à rapprocher séparément",),
    },
    "Pièces": {
        "estimation initiale non vérifiée": ("Montant initial non vérifié dans la source primaire.",),
        "estimation finale non vérifiée": ("Montant final non vérifié dans la source primaire.",),
        "source externe à relire": ("Source externe à soumettre à la relecture humaine.",),
        "rapprochement financier exact absent": ("Aucun rapprochement FTS exact",),
        "export à recouper au catalogue européen": ("Distribution du ZIP non recoupée sur le catalogue européen",),
        "fiche officielle à vérifier": ("Fiche CORDIS indisponible, incomplète ou incohérente",
                                         "Fiche et résultats non consultés, à vérifier manuellement",
                                         "Fiche non consultée, contributions nettes à vérifier",
                                         "Fiche non consultée • contribution nette non vérifiée sur la fiche"),
        "rapport périodique non vérifié": ("Rapport périodique inaccessible ou non vérifié",
                                           "Rapport périodique non consulté",
                                           "Objectif ou travaux à documenter manuellement"),
        "livrables à documenter": ("Catalogue des livrables inaccessible ou non vérifié",
                                     "Catalogue des livrables non consulté",
                                     "Aucun livrable identifié dans le catalogue"),
        "catalogue financier indisponible": ("Catalogue financier indisponible",),
    },
    "Contre-expertise": {
        "calcul différent du signalement": ("Divergence avec le signalement initial",
                                             "Divergence avec le signalement initial."),
    },
}


def _objet(valeur):
    return valeur if isinstance(valeur, dict) else {}


def _codes(obj, cle):
    valeurs = obj.get(cle)
    return {v for v in valeurs if isinstance(v, str)} if isinstance(valeurs, (list, tuple, set)) else set()


def _classer(obj):
    obj = _objet(obj)
    diag = _objet(obj.get("diagnostic"))
    collecte = _objet(obj.get("collecte"))
    fts = _objet(obj.get("fts"))
    piste = _objet(fts.get("piste"))
    codes = (_codes(obj, "limites") | _codes(obj, "avis") | _codes(diag, "limites")
             | _codes(piste, "limites")
             | _codes(diag, "avertissements") | _codes(collecte, "echecs")
             | _codes(_objet(obj.get("suivi")), "limites"))
    groupes = {categorie: [libelle for libelle, motifs in regles.items() if codes.intersection(motifs)]
               for categorie, regles in _REGLES.items()}
    calcul = _objet(obj.get("calcul"))
    cordis = _objet(obj.get("cordis"))
    if "cordis" in obj:
        if type(cordis.get("ecart")) is not int:
            groupes["Sommes"].append("écart entre plafond et nets inconnu")
        elif cordis["ecart"] and "Écart interne CORDIS à expliquer" not in codes:
            groupes["Sommes"].append("plafond et somme des nets différents")
        if type(fts.get("consomme")) is not int:
            groupes["Sommes"].append("consommation inconnue")
    elif not all(type(calcul.get(k)) is int for k in ("initial", "final", "ecart")):
        groupes["Sommes"].append("calcul inconnu")
    elif calcul["ecart"]:
        groupes["Sommes"].append("variation des estimations à expliquer")
    if fts.get("arrondis"):
        groupes["Sommes"].append("arrondi à confirmer")
    if piste.get("limites"):
        groupes["Pièces"].append("piste budgétaire incertaine")
    if any(code.startswith("Export financier ") for code in codes):
        groupes["Pièces"].append("export financier non vérifié")
    if _codes(diag, "avertissements"):
        groupes["Pièces"].append("couverture des données à vérifier")
    comparaison = _objet(obj.get("comparaison"))
    if "différent" in comparaison.values() and not groupes["Contre-expertise"]:
        groupes["Contre-expertise"].append("calcul différent du signalement")
    if "indéterminé" in comparaison.values():
        groupes["Contre-expertise"].append("comparaison incomplète")
    if codes and not any(groupes.values()):
        groupes["Pièces"].append("limite à examiner dans la preuve")
    return {cat: items for cat, items in groupes.items() if items}


def _lignes(groupes):
    return "\n".join(f"{cat} — {', '.join(items)}." for cat, items in groupes.items())


def synthese(obj, budget=320):
    """Complément facultatif du rapport. Ne jamais couper un constat pour le faire tenir."""
    if type(budget) is not int or budget <= 0:
        return ""
    groupes = _classer(obj)
    texte = _lignes(groupes)
    if len(texte) > budget:
        texte = _lignes({cat: items[:1] for cat, items in groupes.items()}) + "\nDétail dans la preuve."
    if len(texte) > budget:
        texte = "À examiner — " + ", ".join(cat.lower() for cat in groupes) + "."
    return texte if len(texte) <= budget else ""


def diagnostic(obj):
    """Vue détaillée locale, indépendante du budget de caractères du rapport du site."""
    texte = _lignes(_classer(obj))
    return (texte + "\n" if texte else "") + "Relecture humaine requise."
