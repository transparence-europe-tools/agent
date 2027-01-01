# De la convention au dossier relu

## Lire les chiffres

Le calcul compare `ecMaxContribution` à la somme des `netEcContribution` du même identifiant. Le coût total est une donnée distincte. Un coût publié à zéro ne devient jamais un dénominateur. Une cellule vide ou masquée reste indéterminée.

Le rapprochement FTS utilise un identifiant de projet exact. Les lignes ayant la même référence budgétaire sont regroupées. Des montants divergents pour une référence, une ligne sans référence ou plusieurs années portant des engagements déclenchent une revue humaine. Les totaux incertains restent vides. Les indices textuels seuls ne suffisent pas.

Le JSON contient des **centimes entiers**, les empreintes SHA-256 des exports, les numéros de lignes et les références budgétaires. Pour chaque référence, les valeurs suivent l’ordre engagement initial, variation, engagement révisé, montant consommé. Les liens indiquent la provenance attendue, sans certifier l’origine d’un fichier fourni par un tiers. Le relevé utilise le format interne du kit, distinct du format JSON de Vigilance.

## Relire les sources

Dans `~/.hermes/profiles/te-citoyen/te-data/ID/`, lire `ID.json` et compléter `TE-ID.md`. Conserver les lignes financières calculées et les trois lignes de sources. Une modification du JSON impose de relancer l’analyse. Si des données manquent, obtenir les pièces officielles et refaire le calcul. Ne pas supprimer un blocage dans le fichier.

- Rouvrir les sources. Vérifier la convention, le statut du projet, les dates, les départs de participants, les éventuels avenants et la couverture des millésimes.
- Remplacer les mentions à compléter par l’organisation coordinatrice, son pays, les objectifs, les livrables et les résultats effectivement observés. Indiquer les limites restantes. Inscrire les dates réelles sous la forme « consulté le AAAA-MM-JJ » pour les sources rouvertes.
- Ne jamais nommer une personne physique. Une suite de majuscules peut produire une alerte, même pour une vraie organisation. En cas d’ambiguïté, suspendre la contribution. Ne pas contourner le filtre en changeant la casse.
- Lancer `python3 kit.py check ID`. Ce contrôle vérifie la structure, les limites techniques, l’intégrité du relevé et certaines lignes de calcul. Il ne certifie ni la consultation des sources ni le contenu scientifique du texte.

## Préparer une contribution

Le mode local est suffisant pour travailler hors plateforme. Pour activer le mode assisté, vérifier d’abord le domaine, le règlement actuel et l’accord de l’équipe pour l’usage envisagé. L’URL actuellement autorisée est limitée au domaine indiqué ci-dessous. En cas de migration, rester en mode local jusqu’à vérification du nouveau domaine et mise à jour du kit.

```sh
python3 kit.py config --mode assiste --pseudo MonPseudo --url https://transparence-europe.eu
python3 kit.py status
python3 kit.py state 101217407
```

L’approbation reste individuelle pour chaque dossier. Utiliser son propre pseudonyme. Contrôler les dépôts existants sur la fiche et le journal local. Si le site indique un dépôt ou si la réservation est incertaine, arrêter. Garder le même navigateur pendant toute la mission.

1. Après relecture personnelle du texte exact, le propriétaire lance `python3 kit.py approve 101217407 --reviewed`. Toute nouvelle modification du texte rend cet accord caduc.
2. Une seule fois, juste avant la saisie, lancer `python3 kit.py begin 101217407` ou demander à l’agent de le faire. Le journal passe à **indéterminé**. Cette commande n’envoie rien. Vérifier la fiche et le texte, puis effectuer soi-même le clic final seulement si tout concorde. L’agent ne clique pas.
3. Si la contribution apparaît effectivement sur le site, relever son numéro et saisir `python3 kit.py confirm 101217407 --reference NUMERO`. La confirmation est une déclaration du propriétaire. Le kit ne la vérifie pas à distance.
4. Sans preuve, laisser le dossier indéterminé. Ne rien renvoyer. En cas d’absence vérifiée manuellement sur la plateforme, seul le propriétaire peut saisir `python3 kit.py reconcile 101217407 --absent`. Il faudra relire et approuver à nouveau.

Les commandes ne constituent pas une séparation technique des droits entre l’utilisateur et un agent disposant d’un terminal. Contrôler les commandes proposées dans Hermès. En cas d’erreur, de captcha, de bouton ambigu ou de changement d’URL, arrêter la session.

## Bilan et préférences

`python3 kit.py report` génère un rapport cumulatif à partir du journal SQLite local. L’adresse facultative se règle avec `python3 kit.py config --email "ADRESSE"` en remplaçant le paramètre par son adresse. Un fichier `rapport.eml` est alors préparé sans envoi. Pour désactiver cette option, utiliser `python3 kit.py config --email ""`. Les anciens brouillons restent sous votre contrôle.

Pour repasser en lecture locale, utiliser `python3 kit.py config --mode local --url ""`.
