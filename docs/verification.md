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

## Préparer une contribution

Le profil démarre en local. Vérifier les règles et les autorisations de la plateforme avant tout usage assisté. Configurer son pseudonyme et l’origine exacte dans le profil du bénévole.

```sh
python3 kit.py config --mode assiste --pseudo MonPseudo --url https://transparence-europe.eu
python3 kit.py status
python3 kit.py state 990000123
python3 kit.py decision 990000123
```

La seule autre origine admise pendant la migration est `https://transparence-europe.encouragingskylark16.chatgpt.site`. Ne jamais suivre automatiquement une redirection entre les deux. Le navigateur doit vérifier l’adresse affichée après chaque changement. Aucune commande du kit ne réserve ni ne contacte un serveur.

1. Vérifier la disponibilité et l’absence de doublon sur la fiche. Demander l’accord du propriétaire pour la réservation. Relever son heure réelle avec fuseau. La commande `decision` enregistre le tirage avant la première tentative du bloc. Les trois premiers dossiers confirmés exigent une relecture. Ensuite un rang est tiré uniformément par bloc de dix confirmations. Un arrêt, un refus et une nouvelle consultation du rang ne font pas avancer le compteur. Le journal SQLite conserve les tirages, les relectures et les tentatives dans `draws`, `reviews` et `attempts`.
2. Le propriétaire relit le dossier puis utilise `python3 kit.py approve 990000123 --reviewed`. Sur un échantillon, il précise `--concordance oui` ou `--concordance non`. Un désaccord impose une nouvelle analyse. Une modification du texte, du rang ou de la configuration d’envoi invalide l’accord.
3. Relire le champ du formulaire et enregistrer cette lecture indépendante en UTF-8 dans un fichier CAPTURE. Ne pas utiliser le fichier d’origine à sa place. Juste avant le clic, utiliser `python3 kit.py begin 990000123 --page URL_AFFICHEE --reserved-at DEBUT_ISO --form CAPTURE`. Remplacer les valeurs par celles observées, en indiquant le fuseau, par exemple `2027-01-01T08:00:00+01:00`. Ajouter `--expires-at FIN_ISO` si la fin est affichée. Un départ futur, une origine différente ou une durée atteignant 30 minutes bloquent la tentative. L’échéance la plus proche prévaut. Ne pas cliquer si le délai est dépassé depuis le contrôle. Le statut devient **indéterminé** avant le clic.
4. Aussitôt après un clic observé, lancer `python3 kit.py submitted 990000123`. Le statut devient **non confirmé**. Si l’on ignore si le clic a eu lieu, conserver **indéterminé**. Dans les deux cas le kit interdit un nouvel envoi.
5. Rouvrir la contribution, vérifier sa présence et relire son contenu. Consigner uniquement les six champs du tableau ci-dessous dans un fichier JSON privé. Le propriétaire utilise `python3 kit.py confirm 990000123 --reference NUMERO --receipt FICHIER`. Un accusé incohérent laisse le blocage en place.

| Champ | Observation obligatoire |
|---|---|
| `id` | Identifiant du projet sous forme de chaîne |
| `reference` | Numéro d’enregistrement visible, unique et identique à celui de la commande |
| `etat` | Valeur `enregistré` après vérification effective |
| `url` | Adresse publique de la page observée, sur la même origine, sans identifiant secret |
| `observe_le` | Horodatage ISO avec fuseau, après la déclaration du clic |
| `markdown_sha256` | Empreinte SHA-256 du texte publié relu indépendamment, UTF-8 et fins de ligne LF |

Le contrôle est local. Le fichier d’observation ne constitue pas une attestation signée par le site. Ne pas recopier l’empreinte attendue pour remplir le reçu. Si le texte publié est inaccessible ou transformé, garder le dossier non confirmé. En cas d’absence effectivement vérifiée, seul le propriétaire peut exécuter `python3 kit.py reconcile 990000123 --absent`. Une nouvelle validation humaine est alors obligatoire. Aucun renvoi automatique.

Le clic final est humain par défaut. L’option locale `python3 kit.py config --automatic` en mode assisté permet au propriétaire de déléguer un clic ordinaire, à condition que la plateforme l’autorise. La commande `begin` doit aussi recevoir `--automatic`. Elle ne réalise aucune action réseau. Les relectures obligatoires et les reprises restent manuelles. Désactiver avec `python3 kit.py config --no-automatic`. Le retour au mode local désactive également cette option.

Les commandes ne constituent pas une séparation technique des droits entre l’utilisateur et un agent disposant d’un terminal. Contrôler les commandes proposées dans Hermès. En cas d’erreur, de captcha, de bouton ambigu ou de changement d’URL, arrêter la session.

## Bilan et préférences

`python3 kit.py report` génère un rapport cumulatif à partir du journal SQLite local. L’adresse facultative se règle avec `python3 kit.py config --email "ADRESSE"` en remplaçant le paramètre par son adresse. Un fichier `rapport.eml` est alors préparé sans envoi. Pour désactiver cette option, utiliser `python3 kit.py config --email ""`. Les anciens brouillons restent sous votre contrôle.

Pour repasser en lecture locale, utiliser `python3 kit.py config --mode local --url ""`.
