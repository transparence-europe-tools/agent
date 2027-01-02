# Comparaison avec Vigilance

Le kit vérifie un rapprochement CORDIS et FTS. Un écart déclenche une relecture. Il ne démontre ni irrégularité ni fraude.

## Retours du 2 janvier 2027 sur les contrôles JSON

Les [tests communautaires B42 à B44](https://github.com/Sifa1220/TRANSPARENCE-EUROPE-VIGILANCE/blob/ad15de92324536d8c0b1de7847bdf3b8e578c2fc/tests/run-publics.sh#L895-L963), le [journal des versions](https://github.com/Sifa1220/TRANSPARENCE-EUROPE-VIGILANCE/blob/ad15de92324536d8c0b1de7847bdf3b8e578c2fc/CHANGELOG.md) et le [vérificateur JSON](https://github.com/Sifa1220/TRANSPARENCE-EUROPE-VIGILANCE/blob/ad15de92324536d8c0b1de7847bdf3b8e578c2fc/scripts/verifier_sortie_json.py) ont été lus à la révision `ad15de92` de Vigilance 1.8.6. Le projet attribue la méthode à **COMPAGNON pour Fabrice**, d’après les travaux communautaires Transparence Europe, sous [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) avec les [réserves du projet sur les éléments tiers](https://github.com/Sifa1220/TRANSPARENCE-EUROPE-VIGILANCE/blob/ad15de92324536d8c0b1de7847bdf3b8e578c2fc/README.md). Nous avons transposé les cas en Python avec des chiffres fictifs et les règles du kit. Aucun programme communautaire n’a été exécuté ou intégré.

| Cas signalé et correction dans Vigilance | Ce que le test a montré dans notre kit | Contrôle local ajouté |
|---|---|---|
| B42, type inattendu, corrigé en 1.8.5 | Une liste en guise de `label` ou un objet en guise de `operation` passait sans contrôle. Une collection `claims` booléenne ou contenant un booléen provoquait une erreur Python. | Refuser explicitement les champs et collections invalides, y compris en comparaison stricte. L’absence d’une liste facultative et une liste vide restent admises. Une valeur JSON nulle pour la liste est refusée. |
| B43, calcul absent, corrigé en 1.8.5 | Deux relevés identiques pouvaient être déclarés concordants alors qu’une affirmation `calculation` ne fournissait pas de `computation`. | Compter les calculs non vérifiés quand le bloc facultatif manque ou vaut `null`. L’égalité des relevés ne confirme pas ces calculs. Si le bloc existe, recalculer la somme, la différence ou le ratio en centièmes à partir des faits identifiés. Une valeur inconnue ne devient jamais zéro. |
| B44, preuve invalide, corrigé en 1.8.6 | Les faits et affirmations pouvaient citer un booléen comme source ou un repère blanc. Sur une infrastructure, un repère composé d’espaces pouvait même correspondre à l’en-tête d’un extrait. | Chaque preuve doit comporter deux textes non vides après retrait des espaces, `source_id` et `locator`. Vérifier chaque élément de la liste d’une affirmation. Pour les preuves natives, contrôler les adresses et les repères de lignes CORDIS, puis le repère primaire de tout ouvrage. |

La commande `compare` prend deux relevés du kit pour un même dossier CORDIS. Elle peut lire les annexes facultatives `established_facts`, `claims` et `hypotheses`. Les identifiants et questions restent nécessaires au rapprochement des affirmations. Le kit ne traduit pas l’intégralité du format de Vigilance et ne certifie ni le texte libre ni l’authenticité d’une source. La comparaison de deux relevés identiques peut réussir tout en signalant une absence de calcul. Un échec de structure provoque un refus nommé avec le code de sortie du kit. Les anciens dossiers ne sont pas réécrits.

Les [tests de régression](../tests/test_regressions_communautaires.py) s’exécutent hors ligne avec `python3 -B -m unittest discover -s tests -p 'test_regressions_communautaires.py' -v`. Ils complètent le prévol historique de 39 contrôles.

## Référence historique et périmètre de la version 1.7.11

Comparaison du 1er janvier 2027 avec [Sifa1220/TRANSPARENCE-EUROPE-VIGILANCE, révision 6de5a285](https://github.com/Sifa1220/TRANSPARENCE-EUROPE-VIGILANCE/tree/6de5a28529478fc1614012fc99eaa869f3790f80). La [méthode archivée dans le kit](../agent/reference/vigilance.md) reprend le fichier SKILL.md de cette révision. Seules les deux mentions de l’ancienne adresse ont été retirées, comme indiqué dans la [notice](../NOTICE.md). Le [rapport historique](https://github.com/Sifa1220/TRANSPARENCE-EUROPE-VIGILANCE/blob/6de5a28529478fc1614012fc99eaa869f3790f80/tests/RAPPORT-BANCS-PUBLICS-0101.md) porte sur 24 essais de la version 1.7.7. Sa note ultérieure en annonce 38. La [liste à la révision étudiée](https://github.com/Sifa1220/TRANSPARENCE-EUROPE-VIGILANCE/blob/6de5a28529478fc1614012fc99eaa869f3790f80/tests/run-publics.sh) en contient **39**, dont un dernier cas pour les dossiers sans affirmation.

Méthode et objectifs des bancs attribués à **COMPAGNON pour Fabrice**, d’après les travaux communautaires Transparence Europe, sous [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) selon la [licence du projet](https://github.com/Sifa1220/TRANSPARENCE-EUROPE-VIGILANCE/blob/6de5a28529478fc1614012fc99eaa869f3790f80/LICENSE). Les tests, les données fictives et les fonctions Python ont été réécrits pour le kit. Aucun script tiers n’est exécuté. Les résultats ci-dessous décrivent l’adaptation locale, sans certifier l’exécution de la suite amont.

## Tableau des écarts

| Sujet | Vigilance 1.7.11 | Kit Hermès après adaptation |
|---|---|---|
| Calcul CORDIS | Plafond publié et somme des parts nettes comparés au centime. Un montant absent empêche d’établir la somme. | Même calcul en centimes entiers. Un écart non nul produit « Contesté » et bloque le dossier. En l’absence d’opérande, le résultat reste indéterminé. La part d’un seul partenaire reste affichée et identifiée comme telle. |
| Ratios | Quotient en centièmes, demi-unités arrondies en s’éloignant de zéro. | Même règle avec des entiers. Le JSON donne le quotient plafond/coût en centièmes. Le Markdown donne la consommation FTS en pourcentage du plafond à deux décimales. Un dénominateur nul exclut le ratio concerné. |
| Lecture des montants | Conventions et formes déclarées par colonne. | Schéma Horizon interne. Virgule ou point décimal côté CORDIS, séparateurs anglais pour le FTS. Montants négatifs refusés côté CORDIS. Une réduction FTS peut être négative. Le rapport court ne détaille pas toutes les conventions par colonne. |
| Périmètre FTS | Regroupement des lignes répétées par engagement. Rapprochement séparé des millésimes. Une tolérance sur les arrondis exige une justification préalable. | Chaque référence est comptée une fois. L’identifiant du projet doit être exact. Plusieurs années avec engagements ou un conflit exigent une revue. Un résidu inférieur à 50 centimes en valeur absolue reste seulement compatible avec un arrondi lorsque le montant révisé publié est un entier en euros. Les paiements publiés ne prouvent pas le solde final. |
| Documents | Rapport complet et version courte. Tableau des huit causes ordinaires dans le rapport complet. | Le kit produit un relevé local et un Markdown v6 court. L’examen des causes, des avenants et des livrables reste humain. Le JSON interne ne reprend pas le schéma amont complet. |
| Plan v6 | Cinq sections, métadonnées de complétude, constat codé, bloc CORDIS de huit lignes éventuellement condensé. | Cinq sections et six métadonnées dont « Pertinence », avec constats en français. Les huit lignes CORDIS sont obligatoires, suivies des champs FTS. Seule une analyse simple peut être approuvée. |
| Sources | Statut et date de consultation par source. Les extraits fournis sont distingués des sources rouvertes. | Renvois numérotés, fiche officielle du projet et export FTS correspondant. Les consultations restent à renseigner. Une empreinte prouve la stabilité du fichier lu, sans authentifier sa provenance. |
| Longueur | Cible éditoriale inférieure à 3 500 caractères et observation historique proche de 3 900 sur le site. | **3 800 caractères au maximum**, liens et sauts de ligne compris, mesurés par Python sur le texte contrôlé. Le caractère suivant bloque le rapport. Cette borne vient du kit. Aucune mesure en ligne. |
| Comparaison | Localisation des différences. Le moment de l’extraction peut créer un faux écart. | Le comparateur local ignore uniquement deux instants UTC valides au chemin `/provenance/date_extraction_utc`. Dates de consultation, empreintes et montants restent comparés. Le mode strict garde aussi l’instant. La comparaison ne modifie aucun relevé ni l’empreinte d’approbation. |

## Correspondance vérifiable

Chaque numéro correspond à une fonction de [preflight.py](../agent/preflight.py) et à un test distinct de [test_preflight.py](../tests/test_preflight.py). Les cas testent les garanties transposables au kit et explicitent les différences de représentation.

| Bancs | Vérifications locales, dans l’ordre |
|---|---|
| B01 à B05 | Parité avec un calcul décimal indépendant, extraction suivie d’une vérification JSON, somme et ratio avec origine non authentifiée, colonne manquante, convention décimale invalide. |
| B06 à B10 | Deux jeux identiques, localisation au champ modifié, table d’arrondis signés, part absente sans somme partielle, partenaire unique signalé. |
| B11 à B15 | Empreinte du titre à la place du texte libre, affirmations distinctes, net négatif, quatre variantes du schéma, inversion des organismes sans faux changement de montant. |
| B16 à B20 | Première et dernière ligne d’un enregistrement CSV, prérequis Python 3.11, variantes de la question, marque UTF-8 signalée sur les deux fichiers, absence du chemin local. |
| B21 à B25 | Révision lue, références locales des hypothèses, question et préfixe issus du schéma, clés longues et ordre des arguments, fusion des variantes égales. |
| B26 à B30 | Variantes contradictoires conservées, colonne nette absente du schéma, cardinalité du projet, substitution de fichier détectée par les métadonnées, traversée de répertoire dans le ZIP. |
| B31 à B35 | En-têtes répétés, expression du schéma effectivement utilisée, profondeur JSON limitée, régression d’horodatage signalée par COMPAGNON12200, doublon d’identifiant d’affirmation. |
| B36 à B39 | Variantes contradictoires sans clé principale, empreinte du libellé d’organisme modifiée, UTF-8 invalide et chiffre Unicode rejeté dans l’identifiant, aucune affirmation admise avec mention explicite mais hypothèse orpheline refusée. |

Dans le prévol, les comparaisons d’affirmations et d’hypothèses utilisent des objets fictifs en mémoire. Le kit ne produit aucune affirmation au nom d’un tiers. Les déclarations testées sont celles du schéma interne immuable. Aucun référentiel exécutable fourni avec les données n’est chargé. Les contrôles de stabilité vérifient les métadonnées avant et après lecture, sans verrouiller les fichiers.

## Reproduction locale

Depuis la racine du dépôt, avec Python 3.11 ou supérieur, exécuter `python3 -B -m unittest discover -s tests -p 'test_preflight.py' -v`. Le prévol installé rejoue les 39 bancs en mémoire, sans profil, fichier temporaire ni réseau. Il lève une erreur au premier échec, avec le numéro concerné. Les tests complémentaires d’intégration utilisent des répertoires temporaires et se lancent séparément.

## Utiliser les contrôles

Après installation, lancer `python3 kit.py selftest`. Chaque opération du moteur passe également les 39 bancs avant toute lecture de dossier. Un échec interrompt le traitement. Les tests d’installation et d’intégration se lancent séparément avec pytest.

Pour comparer deux relevés locaux d’un même dossier, lancer `python3 kit.py compare premier.json second.json`. L’option `--strict` inclut l’instant d’extraction et l’ordre des collections. En mode courant, une heure de consultation différente ou un centime différent reste un écart. Une concordance ne valide ni la provenance des fichiers ni le dossier.
