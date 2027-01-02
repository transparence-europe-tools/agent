# Vérifier un projet de recherche européen

## Choisir les pièces utiles

Pour une vérification courante, cherchez la convention dans le [jeu de données Horizon Europe](https://data.europa.eu/data/datasets/cordis-eu-research-projects-under-horizon-europe-2021-2027). Téléchargez vous-même la distribution **HORIZON Projects** au format CSV compressé. Conservez son adresse, sa date de consultation et le ZIP d’origine. Le kit lit localement `project.csv` et `organization.csv`. Le [catalogue européen](https://data.europa.eu/api/hub/search/datasets/cordis-eu-research-projects-under-horizon-europe-2021-2027) indique une fréquence mensuelle. Vérifiez la date de la distribution avant chaque analyse.

Utilisez [SPARQL EURIO](https://cordis.europa.eu/about/sparql) sur demande pour croiser la convention, les rôles des organismes et les montants bruts. Le graphe couvre la recherche européenne, notamment FP7, Horizon 2020 et Horizon Europe. Sa couverture dépend des relations publiées. Un projet manquant ne permet aucune conclusion sur les aides reçues ailleurs. Pour explorer plusieurs projets, préférez les [exports locaux du graphe](https://data.europa.eu/data/datasets/named-graphs-from-eurio-knowledge-graph). La fréquence annuelle indiquée dans leurs [métadonnées](https://data.europa.eu/api/hub/search/datasets/named-graphs-from-eurio-knowledge-graph) concerne ces exports. La fraîcheur du service interactif reste à vérifier.

| Contrôle | Méthode | Limite |
|---|---|---|
| Projet | Comparer séparément coût total, plafond européen, dates et empreinte du titre. | Plusieurs projets ou subventions pour le même identifiant exigent un examen. |
| Brut | Croiser le PIC à neuf chiffres et le rôle avec `ecContribution` dans le ZIP. | Un rôle, un identifiant, une devise ou un montant absent laisse la comparaison inconnue. |
| Net | Avec accord, rapprocher `netEcContribution` de la fiche française par référence CORDIS (RCN) et rôle, tiers compris. Vérifier le total et chaque part. | Un écart d’un centime par ligne peut être masqué par le total. Sans lecture de la fiche, le net reste à vérifier manuellement. |
| Paiements | Vérifier les références et millésimes dans le [Financial Transparency System de l’UE](https://ec.europa.eu/budget/financial-transparency-system/help.html). | Une part EURIO, un plafond ou une consommation publiée ne prouvent aucun paiement définitif. |

Exemple fictif. Un bénéficiaire reçoit une affectation de 100 € bruts et conserve 75 € nets. Un tiers lié apparaît pour 0 € brut et 25 € nets. Le financement est de 100 €. Additionner les deux ventilations le doublerait. Ne déduisez aucun lien des seuls montants. La définition des relations figure dans [l’ontologie EURIO](https://op.europa.eu/en/web/eu-vocabularies/eurio).

## Demander un recoupement

Dans Hermès Desktop, ouvrez les réglages du plugin **te-benevoles**, saisissez **oui** dans **Autoriser le contrôle CORDIS**, enregistrez et relancez Hermès. La commande de discussion `/transparence` confirme le réglage. **Non** retire l’autorisation. Une valeur vide conserve la préférence précédente.

Dans le profil **te-citoyen**, indiquez le numéro de convention et l’emplacement du ZIP local. Ne joignez aucun export au dialogue. Exemple fictif à adapter.

> Compare la convention 999999907 à mon ZIP CORDIS local avec SPARQL. Indique combien de contributions brutes sont vérifiables. Je demande aussi la lecture de la fiche de ce projet pour vérifier les parts nettes. Ne réserve et ne dépose rien.

Pour une [installation manuelle](technique.md#installer-manuellement), les commandes équivalentes sont les suivantes.

```sh
python3 kit.py config-sparql etat
python3 kit.py config-sparql activer
python3 kit.py comparer-cordis 999999907 --cordis "archive-locale.zip" --sparql --lire-fiche
python3 kit.py config-sparql desactiver
```

- Le graphe exige la préférence active **et** `--sparql` à chaque demande, même avec un cache. L’installation, la démonstration et l’analyse locale ordinaire ne le contactent jamais.
- Sans `--lire-fiche`, aucune page HTML CORDIS n’est consultée. Pour `comparer-cordis`, cette option ajoute une seule lecture de la fiche française. Pour `analyser-mission --sources-ue`, elle autorise également les deux onglets de suivi de cette convention. Le kit ne suit aucun lien trouvé dans la page ou dans le texte de mission.
- Les lectures HTML sont bornées aux chemins `/project/id/ID/fr`, `/project/id/ID/reporting` et `/project/id/ID/results`. Le [robots.txt de CORDIS](https://cordis.europa.eu/robots.txt) exclut notamment `/data/`, `/search`, `/publication/` et certains formats téléchargeables. Le kit ne parcourt ni le site ni ces répertoires et ne télécharge aucun ZIP CORDIS automatiquement.

## Interpréter le diagnostic

| État | Suite à donner |
|---|---|
| Concordance numérique, code 0 | Les données contrôlées concordent. Continuer les vérifications documentaires et FTS. |
| Contrôle partiel, code 0 | Indiquer la couverture effective. Une lecture facultative omise, une donnée SPARQL manquante, une panne ou une troncature signalée ne valent jamais zéro. Les contrôles indépendants continuent. |
| Non vérifié, code 1 | Examiner tout écart établi, doublon ambigu, réponse incohérente ou échec d’une lecture de fiche demandée. Une lacune ailleurs ne lève aucun blocage. |

Le diagnostic seul ne valide rien. Il laisse le journal et les versions du dossier intacts. Une anomalie ne constitue pas une preuve de fraude. La relecture et le dépôt manuel restent du ressort du bénévole.

## Sources techniques et preuves locales

Le [guide officiel](https://cordis.europa.eu/about/sparql) décrit SPARQL et les limites des requêtes fédérées. L’[éditeur public CORDIS](https://cordis.europa.eu/datalab/sparql-endpoint) utilise `https://cordis.europa.eu/datalab/sparql-api`. Le kit admet deux modèles fixes de `SELECT DISTINCT` par numéro de projet de 5 à 12 chiffres ASCII. Une requête contrôle les données du projet et l’autre ses rôles. Les relations sont suivies dans les deux sens définis par [EURIO](https://data.europa.eu/s66). Une part doit être reliée au rôle et à une subvention du projet. Sans ce lien, le rôle reste visible avec une part inconnue. Aucune requête libre, fédération distante, pagination ou relance. Les réponses identiques sont dédupliquées et les ressources ambiguës ne sont jamais additionnées.

Les limites suivantes sont celles du kit. Les pages officielles consultées ne garantissent ni quota ni délai de service. Chaque GET HTTPS part sans clé, cookie, proxy ou redirection. Connexion de 5 secondes au maximum, budget de 18 secondes par lecture, 512 Kio par réponse SPARQL et 2 500 000 octets par page HTML. Les seuils de 8 lignes pour le projet et de 201 pour les rôles servent à détecter une troncature. À partir du seuil, aucun chiffre de la réponse concernée n’est retenu.

Le cache EURIO reste privé et valable au plus 24 heures. Il conserve les dates initiales. Utilisez `--actualiser` pour demander une nouvelle lecture. Un échec ne rétablit aucune donnée précédente. La preuve de diagnostic dans `te-data/.cordis-sparql/ID/` conserve les sources, horodatages, requêtes, empreintes, lignes CSV et valeurs filtrées. Les écarts en centimes valent montant externe moins montant du ZIP. Aucune page brute, aucun nom et aucune coordonnée ne sont enregistrés. L’empreinte seule ne certifie pas l’origine du ZIP.

**Réutilisation.** Les [mentions légales de CORDIS](https://cordis.europa.eu/about/legal) placent le contenu éditorial appartenant à l’Union sous [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) sauf exception. Citez l’Union européenne, CORDIS, le lien et les modifications. Vérifiez les droits propres aux tiers et à chaque distribution. Le ZIP CSV de projets Horizon Europe renvoie à la [décision 2011/833/UE](https://eur-lex.europa.eu/eli/dec/2011/833/oj). Les licences des données sont distinctes de celle du code.

Sources et conditions consultées le 2 janvier 2027. La disponibilité du service et la couverture d’un projet donné doivent être contrôlées au moment de l’essai.
