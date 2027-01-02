"""Rapports locaux. Les chiffres du signalement ne sont jamais des opérandes."""
from datetime import date
from decimal import Decimal
import re

if __package__:
    from .mission import classement, MAX_BYTES
    from . import ecarts, signalement
    from .vigilance import lire_json, ratio
else:
    from mission import classement, MAX_BYTES
    import ecarts
    import signalement
    from vigilance import lire_json, ratio

MAX_CHARS = 3800
ORDRE = ("Conclusion", "Financement et calcul", "Objectifs et résultats", "Pertinence et limites", "Sources")
LECTURE = ("Sources", *ORDRE[1:4], "Conclusion")


def classer_ecarts(texte, objet):
    """Ne retrancher ni les preuves ni les réserves pour insérer le résumé."""
    budget = min(320, MAX_CHARS - len(texte.encode("utf-16-le")) // 2 - 1)
    resume = ecarts.synthese(objet, budget)
    if not resume:
        return texte
    titre = "\n## Pertinence et limites\n"
    return texte.replace(titre, titre + resume + "\n", 1)


def reordonner(texte, ordre):
    morceaux = re.split(r"(?m)^## ", texte)
    rubriques = {}
    for bloc in morceaux[1:]:
        titre, _, contenu = bloc.partition("\n")
        rubriques[titre] = contenu.strip()
    if len(morceaux) != 6 or set(rubriques) != set(ORDRE):
        raise ValueError("Structure de rapport incomplète.")
    return morceaux[0].rstrip() + "\n\n" + "\n\n".join(
        "## " + t + "\n" + rubriques[t] for t in ordre) + "\n"


def lire_objet(chemin):
    if not chemin.is_file() or chemin.is_symlink() or chemin.stat().st_size > 100_000:
        raise ValueError("Pièce JSON locale absente ou invalide.")
    obj = lire_json(chemin.read_bytes())
    if not isinstance(obj, dict):
        raise ValueError("Objet JSON attendu.")
    return obj


def confronter(calcul, chemin, mission):
    """Appelé seulement après calcul indépendant. Ne pas recopier le texte initial."""
    contre = mission["type"] == "contre-expertise"
    copie = mission.get("initial")
    if int(bool(copie)) + int(bool(chemin)) != int(contre):
        raise ValueError("Fournir un seul signalement initial pour une contre-expertise.")
    if not contre:
        return {}
    if copie:
        precedent = signalement.extraire(copie, mission, calcul)
    elif hasattr(chemin, "is_file") and chemin.suffix.lower() != ".json":
        if chemin.is_symlink() or not chemin.is_file() or chemin.stat().st_size > MAX_BYTES:
            raise ValueError("Fichier du signalement invalide.")
        texte = chemin.read_text(encoding="utf-8-sig")
        precedent = signalement.extraire(texte, mission, calcul)
    else:
        precedent = lire_objet(chemin)
    if precedent.get("id") != mission["id"] or not isinstance(precedent.get("champs"), dict):
        raise ValueError("Signalement d’un autre dossier ou champs manquants.")
    initial = precedent["champs"]
    if not initial or set(initial) - set(calcul):
        raise ValueError("Champs du signalement absents ou non comparables.")
    resultat = {}
    for cle, valeur in calcul.items():
        avant = initial.get(cle)
        if avant is not None and type(avant) is not int:
            raise ValueError("Entiers en centimes ou dixièmes de point requis.")
        resultat[cle] = ("indéterminé" if avant is None or valeur is None else
                         "concordant" if valeur == avant else "différent")
    return resultat


def entete(type_mission, numero, champs, bloque):
    if type_mission != "contre-expertise":
        return "", "Analyse simple", "Aucun"
    ref = "#" + numero if numero else None
    titre = "Contre-expertise" + (" (" + ref + ")" if ref else "") + " · "
    if ref and champs and not bloque and set(champs.values()) == {"concordant"}:
        return titre, "Contre-expertise concordante", ref
    # En v6, une divergence ne doit jamais être présentée comme une concordance.
    return titre, "Analyse simple", "Aucun"


def comparaison(champs):
    if not champs:
        return ""
    return "\nComparaison après calcul — " + ", ".join(k.replace("_", " ") + " " + v
                                                        for k, v in champs.items()) + "."


def variation(initial, final):
    if type(initial) is not int or type(final) is not int or not 0 < initial <= 10**18 or not 0 <= final <= 10**18:
        raise ValueError("Base strictement positive et montants entiers en centimes requis.")
    return dict(initial=initial, final=final, ecart=final-initial,
                variation_dixiemes=ratio(final-initial, initial, 1000))


def sources_mission(mission, pieces):
    if not isinstance(pieces, list) or not 1 <= len(pieces) <= 3:
        raise ValueError("Une à trois sources requises.")
    notes, urls, avertissements = [], [], []
    for n, item in enumerate(pieces, 1):
        if not isinstance(item, dict):
            raise ValueError("Métadonnées de pièce attendues.")
        url = item.get("url")
        if not isinstance(url, str) or not url.strip():
            raise ValueError("Adresse de source absente ou invalide.")
        cat = classement(url, mission["sources"])
        if url in urls:
            raise ValueError("Source dupliquée.")
        urls.append(url)
        if cat == "relecture humaine":
            avertissements.append("Source externe à soumettre à la relecture humaine.")
        if item.get("accessible") is False:
            if n == 1:
                raise ValueError("Pièce primaire inaccessible. Aucun rapport.")
            notes.append(f"[{n}] Inaccessible. Aucune donnée retenue.")
            continue
        if item.get("accessible") is not True or (n == 1 and item.get("primaire") is not True):
            raise ValueError("Lecture effective d’une pièce primaire requise.")
        if any(not isinstance(item.get(k), str) or not item[k].strip() or len(item[k].splitlines()) != 1
               for k in ("date", "nature", "version")):
            raise ValueError("Date, nature et version de la pièce attendues en texte non vide.")
        jour = date.fromisoformat(item["date"])
        if jour > date.today():
            raise ValueError("Date de consultation future.")
        notes.append(f"[{n}] Nature : {item['nature']}. Version : {item['version']}. Consulté le {jour}.")
    return notes, urls, avertissements


def lignes_urls(urls):
    return "\n".join(f"[{i+1}] {u}" for i, u in enumerate(urls + ["Non utilisée"] * (3-len(urls))))


def infrastructure(mission, pieces, signalement, eur, *, attestation=None):
    # Ne pas prendre les chiffres annoncés dans la mission comme preuve.
    if pieces.get("id") != mission["id"] or pieces.get("perimetre_comparable") is not True:
        raise ValueError("Identifiant et comparabilité des estimations à vérifier.")
    notes, urls, avis = sources_mission(mission, pieces["sources"])
    resultat = variation(pieces["initial"], pieces["final"])
    comparaison_initiale = confronter(resultat, signalement, mission)
    delta = resultat["variation_dixiemes"]
    taux = f"{'−' if delta < 0 else '+'}{abs(delta)//10},{abs(delta)%10} %"
    annonces = mission["chiffres"]
    if any(k in annonces and Decimal(annonces[k])*100_000_000 != resultat[k] for k in ("initial", "final")):
        avis.append("Différence avec les estimations annoncées, contrôler le périmètre.")
    limites = []
    attestation = attestation or {}
    for cle in ("initial", "final"):
        if not attestation.get(cle):
            limites.append("Montant " + cle + " non vérifié dans la source primaire.")
    # Les seules valeurs monétaires du rapport sont les opérandes et le calcul dérivé.
    libres = [pieces[k] for k in ("repere", "objectifs", "limites", "projet")]
    libres.extend([pieces.get("modele", ""), *notes])
    if any(re.search(r"(?i)€|\beur(?:os?)?\b|\b(?:USD|CHF|GBP)\b|[$£]|%", s) for s in libres):
        raise ValueError("Montant libre sans preuve dans le texte.")
    ident = mission["id"]
    if "différent" in comparaison_initiale.values():
        limites.append("Divergence avec le signalement initial.")
    prefixe, constat, associe = entete(mission["type"], mission.get("numero"), comparaison_initiale, limites)
    titre = prefixe + pieces["projet"]
    reserve = " ".join(avis + limites)
    confiance = ("Faible, car les montants restent à confirmer dans la source primaire." if limites
                 else "Moyen, car la variation des estimations est reproductible mais la cause reste à documenter.")
    if "différent" in comparaison_initiale.values():
        confiance = "Faible, car le calcul indépendant diverge du signalement initial."
    contexte = "\n".join(notes)
    texte = f"""# {ident} — {titre}

- Date de vérification — {date.today()}
- Modèle — {pieces.get("modele", "Non précisé")}
- Constat — {constat}
- Résultat du calcul — {"Indéterminé" if limites else "Calcul reproduit"}
- Signalement associé — {associe}
- Pertinence — Impact à confirmer

## Conclusion
Confiance : {confiance}

## Financement et calcul
[1] {pieces['repere']}. Montants en euros sur un périmètre et une base de prix comparables.
[1] Variation absolue = {eur(resultat['final'])} − {eur(resultat['initial'])} = {eur(resultat['ecart'])}.
[1] Variation relative = ({eur(resultat['ecart'])} / {eur(resultat['initial'])}) × 100 = {taux} après arrondi au dixième, moitié à l’opposé de zéro.
{contexte}

## Objectifs et résultats
{pieces['objectifs']}

## Pertinence et limites
{pieces['limites']} Une estimation de coût ne prouve ni un paiement ni une perte. {reserve}{comparaison(comparaison_initiale)}

## Sources
{lignes_urls(urls)}
"""
    bilan = dict(calcul=resultat, comparaison=comparaison_initiale, avis=avis, limites=limites)
    return classer_ecarts(texte, bilan), bilan
