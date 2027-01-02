"""Assembler les formats autonomes à partir des références distribuées avec le moteur."""
import argparse
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
REFERENCES = ("methode.md", "sources.md", "format.md")
INTRO = """# Vérifier un dossier sans installation

1. Copiez **tout le bloc** ci-dessous avec le bouton de copie en haut à droite et collez-le dans votre assistant habituel.
2. Dans le message suivant, collez la mission anonymisée, son identifiant et les passages utiles des pièces publiques. Ajoutez leurs liens et dates de consultation. Gardez les fichiers complets et les données personnelles hors du dialogue.
3. Vérifiez les montants, les sources et les limites de la réponse avant de décider de la suite. Ce mode ne tient aucun journal de doublons et ne vérifie pas automatiquement le format.

````markdown
Attends ma mission dans un message séparé. Pour commencer, demande-moi uniquement le texte anonymisé, la référence et les sources disponibles. N’utilise jamais l’exemple ci-dessous comme mission réelle.

"""
EXEMPLE = """
## Exemple fictif de raisonnement à reproduire

Première analyse, ouvrage FICTIF-12. Deux extraits anonymisés d’un même tableau fictif, page physique 9, estiment à périmètre constant un coût initial de 90 M€ et un coût révisé de 108 M€. Aucun lien ni justificatif de paiement n’est fourni.

Réponse attendue pour cet exemple uniquement
- Sommes — 108 − 90 = +18 M€, soit 100 × 18 / 90 = +20 %. Cette variation porte sur des estimations. Paiement et part de l’UE inconnus.
- Dates — vérifier la date des prix avant d’attribuer la variation à un surcoût.
- Pièces — demander la source primaire, son URL, la date de consultation et le détail de la révision. Confiance faible. Pas de rapport prêt à déposer.

Fin de l’exemple. Applique la méthode à la mission que je fournirai séparément.
````
"""


def editions():
    base = RACINE / "agent" / "references"
    textes = {nom: (base / nom).read_text(encoding="utf-8") for nom in REFERENCES}
    for nom, texte in textes.items():
        yield Path("skills/transparence-europe/references") / nom, texte
    yield Path("PROMPT.md"), INTRO + "\n".join(textes.values()) + EXEMPLE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true", help="Vérifier les copies sans modifier les fichiers")
    action.add_argument("--write", action="store_true", help="Régénérer les copies")
    args = parser.parse_args()
    ecarts = []
    for relatif, texte in editions():
        cible = RACINE / relatif
        if cible.resolve() != cible:
            raise SystemExit(f"Lien refusé dans {relatif}")
        if args.write:
            cible.parent.mkdir(parents=True, exist_ok=True)
            cible.write_text(texte, encoding="utf-8", newline="\n")
        elif not cible.is_file() or cible.read_text(encoding="utf-8") != texte:
            ecarts.append(str(relatif))
    if ecarts:
        raise SystemExit("À régénérer avec --write : " + ", ".join(ecarts))


if __name__ == "__main__":
    main()
