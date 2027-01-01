# De la convention au dossier relu

## Lire les chiffres

Le calcul compare `ecMaxContribution` à la somme des `netEcContribution` du même identifiant. Le coût total est une donnée distincte. Un coût publié à zéro ne devient jamais un dénominateur. Une cellule vide ou masquée reste indéterminée.

Le rapprochement FTS utilise un identifiant de projet exact. Les lignes ayant la même référence budgétaire sont regroupées. Des montants divergents pour une référence, une ligne sans référence ou plusieurs années portant des engagements déclenchent une revue humaine. Les totaux incertains restent vides. Les indices textuels seuls ne suffisent pas.

Le JSON contient des **centimes entiers**, les empreintes SHA-256 des exports, les numéros de lignes et les références budgétaires. Pour chaque référence, les valeurs suivent l’ordre engagement initial, variation, engagement révisé, montant consommé. Les liens indiquent la provenance attendue, sans certifier l’origine d’un fichier fourni par un tiers. Le relevé utilise le format interne du kit, distinct du format JSON de Vigilance.

## Revoir une fiche de preuve

L’analyse produit `te-data/preuves/ID.json` et `te-data/preuves/ID.md`, y compris si une pièce manque. La fiche courte indique les lignes à rapprocher, les composantes du calcul, la version du kit et ce qui reste à vérifier. La lecture locale des exports et la consultation de la page publique sont deux événements distincts. Une URL d’origine n’atteste pas une consultation.

- Pour préparer une contribution, fournir à l’analyse l’option `--consulted-at` avec la date, l’heure et le fuseau réels de la consultation de la fiche CORDIS. Sans observation, ne pas indiquer d’heure. Le dossier reste un brouillon. L’heure de fin de lecture des fichiers locaux est enregistrée par le script.
- Vérifier la convention, les deux sources, les dates et les réserves. Refaire la soustraction à partir des parts nettes et vérifier chaque référence budgétaire. Une donnée inconnue ne vaut jamais zéro.
- Le journal conserve les identifiants déjà traités. Un fichier facultatif `te-data/deja-traites.json` peut ajouter des exclusions, par exemple `["990000123"]`. Un fichier invalide bloque la vérification. La fonction `check_duplicate` accepte aussi un lecteur de liste commune. Aucun service distant n’est configuré.

## Relire les sources

Dans `~/.hermes/profiles/te-citoyen/te-data/ID/`, lire `ID.json` et compléter `TE-ID.md`. Conserver les métadonnées, les lignes financières calculées et les trois lignes de sources. Ne saisir aucun nouveau chiffre dans la prose, hormis les renvois et dates de consultation. Une modification du JSON impose de relancer l’analyse. Si des données manquent, obtenir les pièces officielles et refaire le calcul. Ne pas supprimer un blocage dans le fichier.

- Rouvrir les sources. Vérifier la convention, le statut du projet, les dates, les départs de participants, les éventuels avenants et la couverture des millésimes.
- Remplacer les mentions à compléter par l’organisation coordinatrice, son pays, les objectifs, les livrables et les résultats effectivement observés. Indiquer les limites restantes. Inscrire les dates réelles sous la forme « consulté le AAAA-MM-JJ » pour les sources rouvertes.
- Ne jamais nommer une personne physique. Une suite de majuscules peut produire une alerte, même pour une vraie organisation. En cas d’ambiguïté, suspendre la contribution. Ne pas contourner le filtre en changeant la casse.
- Lancer `python3 kit.py check ID`. Ce contrôle vérifie la structure, les limites techniques, l’intégrité du relevé et certaines lignes de calcul. Il ne certifie ni la consultation des sources ni le contenu scientifique du texte.

## Lire une mission

Le bénévole réserve et dépose dans le même navigateur. Il dispose au plus de 30 minutes. L’agent produit un fichier et s’arrête. L’option de dépôt automatique est désactivée. Si une ancienne configuration l’activait, le propriétaire peut rétablir un fonctionnement local avec `python3 kit.py config --mode local --no-automatic --url https://transparence-europe.eu`. Aucune configuration n’est changée en silence.

Dans Hermès, joindre le fichier ou coller le texte à la compétence. Les exemples ci-dessous permettent de reproduire le parcours hors ligne en ligne de commande. Les chemins sont locaux. Ne jamais passer le contenu d’une mission en tant que commande.

```sh
python3 kit.py site
python3 kit.py mission tests/fixtures/ouvrage.md
python3 kit.py mission tests/fixtures/convention.txt
python3 kit.py rapport tests/fixtures/ouvrage.md --pieces tests/fixtures/pieces.json
```

`mission -` lit le texte sur l’entrée standard. Ajouter `--id` pour préciser une référence manquante après vérification. Les identifiants gardent les tirets et zéros initiaux. La fonction locale `mission.lire` distingue les données annoncées et les consignes inertes. Le résumé de la commande limite l’exposition de texte libre. Les champs absents restent à confirmer. Le moteur n’exécute pas la page. `site URL1 URL2` contrôle les origines déclarées y compris celles des redirections intermédiaires. Il ne suit aucun lien.

## Rapports et contre-expertise

Pour une convention numérique Horizon Europe, ajouter `--mission CHEMIN` à la commande analyse du guide principal. Les exports restent les opérandes. Deux millésimes FTS maximum permettent de respecter les trois lignes de sources avec l’archive CORDIS. Les dates de lecture des exports locaux et l’horodatage déclaré de la consultation de la fiche en ligne sont distincts.

Pour un ouvrage, le bénévole relève les deux estimations sur une pièce primaire, les convertit en centimes entiers et confirme que le périmètre et les prix sont comparables. S’inspirer du [relevé fictif](../tests/fixtures/pieces.json). Le générateur français du site exprime ces estimations en millions d’euros. Le calcul emploie les montants du relevé indépendant. Le premier lien est la pièce primaire dont proviennent les montants. Un lien inaccessible est signalé avec `"accessible": false` et ne peut servir de preuve. Sans pièce primaire, la commande s’arrête. La vérification de l’accès et le relevé des chiffres restent documentaires.

Les domaines officiels de l’UE et les liens cités par la mission sont distingués des autres URL HTTPS. Une pièce non mentionnée sur un autre domaine suscite une demande de relecture, sans rejet automatique. Aucun lien n’est téléchargé. Ne fournir ni identifiants de connexion ni URL privées.

Pour une contre-expertise, séparer le signalement initial et fournir `--initial CHEMIN` à la commande analyse ou rapport. Le moteur lit [le fichier de comparaison](../tests/fixtures/initial.json) après le calcul. Le champ `id` doit correspondre. Les champs financiers se comparent en centimes, la variation relative en dixièmes de point. Chaque champ reçoit l’état concordant, différent ou indéterminé. Les divergences nécessitent une relecture.

Le dossier privé de chaque mission contient `TE-ID.md` pour l’ordre d’import du site et `lecture.md` pour l’ordre sources, financement, objectifs, pertinence, conclusion. Les versions sont générées ensemble. Toute modification manuelle ultérieure exige une nouvelle vérification. Seule la première peut être importée. Le rapport d’infrastructure conserve les calculs dans `calcul.json` sans écrire d’événement de dépôt.

## Arrondis du FTS

Calculer la somme des centimes signés avant toute comparaison. L’écart conservé est le total publié moins cette somme. Un résidu non nul strictement inférieur à 50 centimes en valeur absolue est compatible avec un arrondi si le total publié est un nombre entier d’euros. Garder les montants de la source et signaler le résidu pour relecture. À exactement 50 centimes, la règle de départage reste inconnue. Les valeurs manquantes, divergences entre lignes, incohérences au centime et autres écarts de périmètre restent bloquants. Cette règle ne s’applique jamais à la somme des parts nettes CORDIS.

## Dépôt et suivi

Le bénévole contrôle la disponibilité et les doublons sur la plateforme. L’agent ne réserve, ne libère et ne dépose rien. Les anciennes opérations de suivi manuel du journal restent disponibles pour rapprocher les dossiers existants. Ne jamais rejouer une tentative incertaine. Le module expérimental `depot.py` n’est pas relié aux commandes et ne dispose d’aucun transport réseau. Voir [les limites du contrat observé](site-v2.md).

## Bilan et préférences

`python3 kit.py report` génère un rapport cumulatif à partir du journal SQLite local. L’adresse facultative se règle avec `python3 kit.py config --email "ADRESSE"` en remplaçant le paramètre par son adresse. Un fichier `rapport.eml` est alors préparé sans envoi. Pour désactiver cette option, utiliser `python3 kit.py config --email ""`. Les anciens brouillons restent sous votre contrôle.

Pour repasser en lecture locale, utiliser `python3 kit.py config --mode local --no-automatic --url https://transparence-europe.eu`.

## Retrouver les versions

Demandez à Hermès « Réanalyse ce dossier en conservant les versions précédentes ». Pour une convention, le moteur ajoute `--reanalyse` à la commande `analyse`, avec les mêmes types de pièces. Pour un ouvrage, il ajoute cette option à `rapport`. Les contrôles des sources et les exigences de relecture restent les mêmes.

- Le dossier de référence reste dans `te-data/ID`. Le statut affiché par `state` et les décisions de relecture concernent cette référence. Un recalcul ne réactive aucune autorisation et ne crée aucun envoi.
- Les archives sont dans `te-data/versions/ID/v000001`, puis `v000002`, etc. Chaque répertoire contient le dossier, ses calculs et ses rapports. Pour les conventions, il comprend aussi les deux preuves. Le manifeste `version.json` enregistre les empreintes, le numéro, l’origine de la copie et sa date de création en UTC. La date de consultation des sources reste celle du relevé.
- Le premier calcul est archivé. Les dossiers plus anciens sont copiés à la première reprise. Toute annotation ajoutée à la référence depuis sa dernière copie est conservée dans un numéro distinct. Chaque nouveau recalcul prend un numéro, même lorsque ses montants sont identiques.
- Les copies servent à la consultation et à la comparaison. Pour annoter, travailler sur la référence ou sur une copie personnelle extérieure aux archives. Les archives ne donnent aucun droit de validation ou de dépôt. Conserver les exports sources séparément.
- Une option historique `--replace` remplace explicitement la référence après archivage. Elle est incompatible avec `--reanalyse`. L’agent n’en a pas besoin pour recalculer. Une validation active, une tentative incertaine, un dépôt confirmé ou un doublon empêchent la reprise d’une convention.

Pour les vérifications techniques, depuis le répertoire du kit, avec un identifiant fictif et un numéro à adapter au résultat de la première commande.

```sh
python3 kit.py versions 990000123
python3 kit.py check 990000123 --version 2
```

La liste contrôle les empreintes et la succession des versions. Un dossier dont une pièce a été altérée doit être examiné. Un contrôle de version peut aussi signaler une limite documentaire ou un format ancien. Garder l’archive et utiliser une nouvelle réanalyse pour appliquer les contrôles actuels. Les empreintes locales ne remplacent pas une sauvegarde indépendante.
