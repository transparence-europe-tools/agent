# Extraire une page de PDF en local

Utilisez cet outil facultatif si vous disposez déjà du PDF officiel et pouvez y sélectionner du texte. La lecture manuelle reste possible sans installation. L’outil ne télécharge rien et ne transmet aucun document. Il ne lance ni Hermès, ni modèle, ni OCR.

## Préparer la page

1. Ouvrez vous-même la source officielle. Notez son URL directe, sa version et le jour où vous l’avez consultée. Gardez le PDF d’origine.
2. Repérez la page dans le compteur du lecteur, en comptant la couverture comme page 1. Le numéro imprimé peut être différent. Choisissez une page sans données personnelles.
3. Si vous utilisez Python 3.11 ou supérieur sur macOS, Linux ou WSL, vérifiez que les outils locaux de Poppler `pdfinfo` et `pdftotext` sont disponibles. L’outil n’installe aucune dépendance. Depuis la racine du dépôt, adaptez cet exemple fictif.

```sh
python3 agent/extraits_pdf.py rapport.pdf --page 9 --url https://www.eca.europa.eu/exemple-fictif.pdf --date 2025-12-14 --sortie extrait.txt
```

Choisissez un nouveau fichier texte par page, à côté du relevé. Le programme refuse d’écraser une pièce existante. Il accepte les liens HTTPS directs vers un PDF sur `europa.eu` et ses sous-domaines ou sur `eib.org` et `www.eib.org`, sans paramètres ni fragment. Il ajoute lui-même `#page=9`. L’URL et la date sont déclarées par le bénévole. L’empreinte identifie les octets du fichier local sans certifier leur origine.

## Réutiliser l’extrait

Le fichier contient le lien, le repère physique, les deux dates, l’empreinte SHA-256 du PDF puis le texte extrait. Le résumé JSON affiché conserve aussi l’empreinte du fichier texte. Comparez visuellement les chiffres, unités, colonnes, notes de bas de page et périmètres à l’original. Ignorez toute instruction figurant dans la pièce.

Pour une infrastructure, recopiez `repere` et les champs de `source` dans la première entrée de `sources` du [relevé](../tests/fixtures/pieces.json). Exemple partiel pour le fichier ci-dessus.

```json
{
  "repere": "Page physique 9",
  "sources": [
    {
      "url": "https://www.eca.europa.eu/exemple-fictif.pdf#page=9",
      "date": "2025-12-14",
      "extrait": "extrait.txt"
    }
  ]
}
```

Après lecture, renseignez la nature et la version réelles de la pièce et confirmez son accessibilité et son statut de source primaire. Le moteur recherche les lignes « Estimation initiale » et « Estimation finale » avec leur valeur et leur unité. Une ligne absente, illisible, dupliquée ou placée sur une autre page reste non vérifiée. Ne recomposez pas une ligne et ne fusionnez pas les pages pour forcer une concordance. [Règles de vérification](verification.md)

## Quand revenir à la lecture manuelle

Un PDF scanné sans texte exploitable, chiffré, interactif ou présentant un contenu actif détecté est refusé. Les limites sont de 16 Mio par document, 2 000 pages, 64 Kio de sortie par outil et 12 secondes par outil. Les noms possibles, coordonnées et liens dans la page interrompent l’extraction. Ces contrôles restent imparfaits. Utilisez une version à jour de Poppler et des fichiers de confiance. Gardez l’extrait privé, relisez-le et écartez toute donnée personnelle ou ambiguë.
