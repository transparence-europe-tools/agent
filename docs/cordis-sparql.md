# Vérifier le brut et le net d’un projet CORDIS

**Le prototype est désactivé par défaut.** Une fois la fonction autorisée localement, le bénévole peut demander à Hermès « Compare ce projet avec mon ZIP CORDIS. Vérifie le brut avec SPARQL, le net avec la fiche et indique les organismes manquants. » Le résultat indique séparément la couverture des deux contrôles.

## Comment interpréter le résultat

| Contrôle | Pièces et calcul | En cas d’écart |
|---|---|---|
| Brut | Comparer le montant du rôle EURIO à `ecContribution` dans `organization.csv`. Utiliser l’identifiant d’organisme à neuf chiffres (PIC) et vérifier le rôle. | Une différence sur une ligne comparable exige un examen. Un rôle absent du graphe reste inconnu pour cette source. |
| Net | Comparer chaque `netEcContribution` à la contribution nette en euros de la fiche. Relier le champ `rcn` à `data-organizationrcn` et vérifier le rôle. Inclure les tiers une seule fois. | Une part manquante, un identifiant ambigu ou une différence d’un centime bloque le contrôle, même si le total concorde. |
| Projet | Vérifier le coût total et la contribution UE avec la fiche et les données disponibles dans le graphe. Contrôler les dates et l’empreinte du titre dans EURIO. Comparer la somme des nets au plafond du projet. | Garder les observations distinctes. Examiner toute contradiction établie. |

Un bénéficiaire peut avoir un brut de 100 € et conserver 75 € nets. Un tiers lié peut avoir 0 € brut et 25 € nets. Les deux lignes concordent si le graphe donne 100 € et 0 € et si la fiche indique 75 € et 25 €. Le financement reste de 100 €. Ne jamais additionner les deux ventilations, inférer un lien par montant ou confondre une affectation avec un versement. Dans [EURIO](https://op.europa.eu/en/web/eu-vocabularies/eurio), le champ `isNet` concerne la fiscalité.

### Décisions

- **Concordance numérique, code 0.** Le diagnostic ne relève pas d’écart sur les données contrôlées. Les vérifications documentaires et FTS restent nécessaires.
- **Contrôle partiel, code 0 et avertissements.** Les contrôles obligatoires ont réussi. SPARQL peut manquer de rôles, d’identifiants, de montants ou de champs. Un délai dépassé, une indisponibilité ou une troncature signalée laissent également le dossier continuer. Indiquer le nombre de bruts effectivement comparés. Une observation absente ne devient jamais un zéro.
- **Non vérifié, code 1.** Examiner les limites avant toute remise. Les écarts financiers, les conflits d’identité ou de rôle, une fiche indisponible ou incomplète, les doublons ambigus et les réponses ou caches incohérents restent bloquants. Un avertissement sur une autre ligne ne lève aucun blocage.

Le diagnostic ne délivre jamais d’autorisation. Il ne produit pas de fichier prêt à déposer et n’écrit ni dans les références ni dans le journal. Conserver les règles du dossier, le tirage de relecture et la décision du bénévole. Aucun écart ne permet à lui seul de conclure à une fraude.

## Activation dans Hermès Desktop

Dans le profil qui a installé le plugin, ouvrez les réglages de **te-benevoles**. Saisissez **oui** dans **Autoriser le contrôle CORDIS**, enregistrez et relancez Hermès. La commande de discussion `/transparence` du profil d’installation indique ensuite « SPARQL autorisé sur demande ». Après une migration, attendez la fin de la mise à jour avant de régler cette option. Pour retirer votre autorisation, saisissez **non** et relancez Hermès. Un champ vide conserve le réglage précédent.

Dans **te-citoyen**, donnez uniquement le numéro du projet et l’emplacement local de l’archive. Ne joignez aucun export au dialogue. [Voir un exemple de demande](../README.md#vérifier-les-contributions-cordis). L’installation, la démonstration et la modification de la préférence ne contactent jamais CORDIS.

## Essais techniques sur une installation manuelle

Les commandes suivantes sont réservées aux personnes qui entretiennent une [installation manuelle](technique.md#installer-manuellement). Les bénévoles qui utilisent le plugin peuvent ignorer cette section.

L’exemple technique utilise un identifiant fictif. Fournir le numéro réel de convention et un ZIP local de projets CORDIS contenant `project.csv` et `organization.csv` au format pris en charge. Les exports Horizon Europe et Horizon 2020 ont été essayés chacun sur un projet. La compatibilité avec d’autres schémas reste à vérifier.

```sh
python3 kit.py config-sparql etat
python3 kit.py config-sparql activer
python3 kit.py comparer-cordis 999999907 --cordis "archive-locale.zip" --sparql
python3 kit.py config-sparql desactiver
```

Une préférence absente ou désactivée interdit la comparaison, y compris avec un cache existant. L’option complète `--sparql` est également obligatoire à chaque demande. Les commandes habituelles, dont `analyse` et la réanalyse, ne déclenchent aucune de ces lectures.

## Lectures et preuves privées

La commande relit le ZIP puis la fiche française du projet à chaque exécution. Elle lit le HTML officiel de `https://cordis.europa.eu/project/id/ID/fr`, vérifie l’adresse canonique, les montants du projet, les références d’organismes et les nets. Le lien vers la fiche doit être cité dans le compte rendu. L’option `--consulted-at` conserve une consultation humaine déclarée, distincte de la lecture HTTP et de l’extraction du ZIP.

Deux requêtes SELECT au maximum partent vers `https://cordis.europa.eu/datalab/sparql-api`, utilisé par l’[éditeur CORDIS](https://cordis.europa.eu/datalab/sparql-endpoint). Les requêtes séparent le projet et les rôles pour éviter les doubles comptages. Voir le [guide SPARQL](https://cordis.europa.eu/about/sparql). Les résultats identiques sont dédupliqués. Plusieurs subventions ou des ressources monétaires partagées par plusieurs lignes distinctes demandent un examen.

Le seul paramètre externe variable est le numéro de projet de 5 à 12 chiffres ASCII. Les lectures HTTPS GET sont directes, sans authentification, proxy, redirection ni relance. La connexion est limitée à 5 s avec un budget de 18 s par lecture. Les plafonds locaux sont de 2 500 000 octets pour la fiche et de 512 Kio par réponse SPARQL. Une limite atteinte de 8 lignes projet ou de 201 lignes de rôles signale une réponse potentiellement tronquée. Aucune archive n’est téléchargée par le prototype. Le site de dépôt n’est jamais interrogé.

Le cache EURIO est privé et valable au plus 24 heures. Une lecture depuis le cache garde les horodatages initiaux. Ajouter `--actualiser` pour demander une lecture fraîche. Une actualisation en échec ne rétablit jamais le résultat précédent. Une entrée périmée ne sert à aucun calcul.

Chaque diagnostic écrit une preuve JSON distincte sous `te-data/.cordis-sparql/ID/`. Le format 2 sépare `fiche` pour les nets, `beneficiaires` pour les bruts, `limites` pour les blocages et `avertissements` pour les réserves non bloquantes. Les écarts sont en centimes, valeur externe moins valeur du ZIP. La preuve conserve les sources, dates, lignes CSV, requêtes, empreintes et valeurs filtrées. Elle ne conserve ni page brute, ni nom, ni coordonnées. Les empreintes n’authentifient pas l’origine du ZIP fourni.

Pour tester le kit localement avec des données fictives et des profils temporaires, exécuter `python3 -B -m unittest discover -s tests -v` depuis le dépôt.
