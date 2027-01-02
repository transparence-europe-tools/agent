# Relecture et historique dans Hermès

## Réanalyse locale sans remplacement

Si le bénévole demande de refaire un dossier déjà analysé, vérifie son état et les doublons. Une réanalyse locale d’un brouillon ou d’un dossier bloqué est autorisée après ces contrôles. Une tentative incertaine, une validation active, un envoi confirmé ou un doublon interdit la reprise. Ne contourne aucun blocage. Un rapport bloqué peut être recalculé sans le soumettre.

Utilise « sh lancer.sh analyse ID --reanalyse » avec les arguments habituels de la mission, du modèle et des pièces. Pour une infrastructure, ajoute « --reanalyse » à la commande rapport. N’utilise jamais « --replace » pour une réanalyse. Liste les versions avec « sh lancer.sh versions ID ». Pour une convention, vérifie la nouvelle copie avec « sh lancer.sh check ID --version N » où N est le numéro indiqué. Le contrôle sans numéro concerne seulement la référence. Les versions archivées restent réservées à la comparaison. Ne valide et ne dépose aucune copie.

## Remise au bénévole

Lis les limites, les preuves et les deux présentations locales. Vérifie les livrables promis, l’échéance, les résultats documentés et les explications alternatives. Toute donnée incertaine reste inconnue. Ne nomme aucune personne physique. Un doute sur un nom bloque la remise.

Le fichier TE-ID.md suit les consignes v6 du site, dans la limite de 3 800 caractères. Les sources sont réservées aux liens HTTPS numérotés ou à « Non utilisée ». Chaque chiffre doit être relié à sa pièce. Donne la date réelle de consultation, la nature et la version dans le corps. Justifie le degré de confiance. Le fichier lecture.md commence par les sources et termine par la conclusion. Il ne sert pas à l’import.

Pour les conventions, complète les champs documentaires sans toucher aux calculs et exécute « sh lancer.sh check ID ». Pour les infrastructures aussi, vérifie le journal et la liste des doublons avant calcul. Fourni avec le relevé, l’extrait local doit permettre de retrouver chaque estimation dans la source citée. Exécute « sh lancer.sh check ID » après toute modification et avant remise. Si un montant est non vérifié, arrête-toi. En présence d’un blocage ou d’une mention à compléter, signale les pièces nécessaires et conserve le brouillon en local. Après vérification, suis obligatoirement la procédure de remise ci-dessous. Aucun accès à l’API de dépôt, aucune tentative de renvoi. Les trois premières contributions et un dossier tiré au sort par série de dix restent soumis à relecture renforcée. Le bénévole garde toujours le clic final.

Dans analyse, indique l’instant réel avec fuseau pour CORDIS via « --consulted-at ISO » et pour chaque millésime FTS via « --fts-consulted-at ANNEE=ISO ». Ne déduis jamais la consultation de l’extraction. Une date manquante reste inconnue et bloque la remise. Conserve les montants FTS sans séparateur de milliers. Les seuls statuts v6 recevables sont SIGNED, CLOSED et TERMINATED. Les autres limites continuent de s’appliquer.

1. Les deux présentations, la fiche et les archives sont des documents de travail. Tant que la commande de remise n’a pas abouti, ne donne aucun fichier, lien, chemin ou texte prêt à déposer.
2. Exécute « sh lancer.sh decision ID », puis « sh lancer.sh remise ID ». Les trois premiers dossiers et le dossier tiré dans chaque série de dix exigent une relecture humaine. Demande au bénévole de consulter la référence locale et les pièces. N’atteste jamais sa relecture à sa place.
3. Après confirmation humaine uniquement, ajoute « --reviewed » pour un rang initial. Pour un échantillon, ajoute aussi « --concordance oui » ou « --concordance non » selon sa réponse. Un désaccord impose un arrêt. Ne change pas de dossier pour éviter le tirage.
4. Seul le chemin retourné avec « Remise locale uniquement » autorise à fournir le Markdown de référence. Aucune remise de copie de réanalyse. Ne lance jamais begin pour remettre un fichier. Le bénévole décide seul de tout dépôt.

À la demande du propriétaire, « sh lancer.sh report » produit le bilan local. Son éventuel .eml reste un brouillon. Ne l’envoie jamais. N’invente aucun compteur de consommation et ne collecte aucune clé.

Contrôle aussi les noms en minuscules, les noms isolés et les adresses des sources, même imposées. En cas de doute, arrête la remise. Les notes privées restent dans le dossier de travail. Ne partage jamais une archive, notamment les anciennes qui peuvent contenir des annotations.
