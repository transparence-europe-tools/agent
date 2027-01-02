"""Lecture différée des valeurs comparables d'un signalement copié. Aucune exécution."""
from decimal import Decimal
import re
import unicodedata

if __package__:
    from .mission import IDENT, MAX_BYTES
else:
    from mission import IDENT, MAX_BYTES

CHAMPS = {
    "plafond ue": "plafond", "plafond": "plafond", "coût total": "cout",
    "contributions nettes": "net", "somme des contributions nettes": "net",
    "total net": "net", "écart": "ecart", "écart cordis": "ecart",
    "engagement initial fts": "initial", "variation fts": "variation",
    "engagement révisé fts": "revise", "paiements fts": "consomme",
    "montant consommé fts": "consomme", "estimation initiale": "initial",
    "estimation finale": "final", "variation absolue": "ecart",
    "variation relative": "variation_dixiemes",
}
INCONNU = {"inconnu", "inconnue", "non disponible", "indéterminé", "indéterminée",
           "non vérifié", "n/a", "—", "donnée absente"}
VALEUR = r"([+−-]?(?:[0-9]{1,3}(?: [0-9]{3})+|[0-9]{1,18})(?:[.,][0-9]{1,2})?)"


def valeur(texte, taux=False):
    if texte.casefold() in INCONNU:
        return None
    unite = r" *%" if taux else r"(?: *(?:€|EUR|M€|millions? d[’']euros))?"
    m = re.fullmatch(VALEUR + unite + r"(?: \(montant consommé publié\))?\.?", texte, re.I)
    if not m or len(m[1]) > 26:
        raise ValueError("Valeur ou unité du signalement ambiguë.")
    nombre = Decimal(m[1].replace(" ", "").replace(",", ".").replace("−", "-"))
    v = nombre * (10 if taux else 100_000_000 if re.search(r"M€|million", texte, re.I) else 100)
    if v != int(v):
        raise ValueError("Précision du signalement non comparable.")
    return int(v)


def extraire(texte, mission, calcul):
    if len(texte.encode()) > MAX_BYTES or "\x00" in texte:
        raise ValueError("Taille ou encodage du signalement invalide.")
    texte = unicodedata.normalize("NFC", texte).replace("\u00a0", " ").replace("\u202f", " ")
    ids = set(re.findall(rf"(?im)^# ({IDENT}) — ", texte))
    for valeur_id in re.findall(r"(?im)^[ *-]*(?:ID|Convention|Dossier) *[:—] *([^\n]+)", texte):
        ids.add(valeur_id.strip().strip("*"))
    ids.update(re.findall(rf"(?i)\bTE-({IDENT})\.md\b", texte))
    if ids - {mission["id"]}:
        raise ValueError("Signalement d’un autre dossier.")
    numeros = set(re.findall(r"(?im)^(?:#+ *)?(?:signalement|contribution)(?: initiale?)? *#([0-9]+)", texte))
    if numeros and numeros != {mission.get("numero")}:
        raise ValueError("Numéro du signalement contradictoire.")
    champs = {}

    def ajouter(cle, contenu):
        if cle not in calcul or cle in champs:
            raise ValueError("Champ de comparaison dupliqué ou incompatible.")
        champs[cle] = valeur(contenu, cle == "variation_dixiemes")

    for ligne in texte.splitlines():
        ligne = re.sub(r"^(?:[-*] |\[[123]\] )", "", ligne.strip()).replace("**", "")
        formule = re.search(r"Plafond moins somme des contributions nettes \(\d+ lignes\) = "
                            r"(.+? €) − (.+? €) = (.+? €)\.$", ligne)
        if formule:
            plafond, net, ecart = formule.groups()
            if "plafond" in champs and valeur(plafond) != champs["plafond"]:
                raise ValueError("Plafonds du signalement contradictoires.")
            ajouter("net", net)
            ajouter("ecart", ecart)
            continue
        if not re.search("[:—=]", ligne):
            continue
        champ, sep, reste = re.split(r" *(:|—|=) *", ligne, maxsplit=1)
        champ = champ.casefold()
        if champ not in CHAMPS:
            continue
        if ("fts" in champ and "final" in calcul) or ("estimation" in champ and "final" not in calcul):
            raise ValueError("Nature du montant incompatible.")
        if champ == "variation absolue" and sep == "=" and "=" in reste:
            m = re.fullmatch(r"(.+? €) − (.+? €) = (.+? €)\.?", reste)
            if not m:
                raise ValueError("Formule de variation ambiguë.")
            for k, x in zip(("final", "initial", "ecart"), m.groups()):
                ajouter(k, x)
        elif champ == "variation relative" and sep == "=" and "=" in reste:
            ajouter("variation_dixiemes", reste.rsplit(" = ", 1)[-1].split(" après arrondi")[0])
        else:
            ajouter(CHAMPS[champ], reste)
    if not champs:
        raise ValueError("Aucun champ comparable dans le signalement copié.")
    return {"id": mission["id"], "champs": champs}
