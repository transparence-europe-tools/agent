# Installation manuelle pour les personnes qui entretiennent le kit

Pour les bénévoles, utiliser [la fenêtre d’installation d’Hermès Desktop](../README.md#installer). Les commandes suivantes servent aux essais techniques sur un profil isolé.

## Installer manuellement

Prévoir Git, Python 3.11 ou plus récent et, pour le dialogue, [Hermès Agent](https://hermes-agent.nousresearch.com/). Les scripts Python utilisent uniquement la bibliothèque standard. Les essais de cette version ont été réalisés sur macOS. Linux et Windows via WSL2 restent à confirmer. Sous Windows, exécuter Git, Python et Hermès dans la même distribution WSL2.

Dans un terminal, depuis un dossier de travail :

```sh
git clone https://github.com/transparence-europe-tools/agent.git
cd agent
python3 install.py
python3 install.py --check
python3 kit.py demo
```

Vous pouvez aussi extraire l’archive ZIP fournie par GitHub et lancer les trois commandes Python depuis le dossier extrait.

Le résultat attendu est un dossier fictif avec **0,00 € d’écart et 400,00 € consommés**. Les fichiers sont dans `~/.hermes/profiles/te-citoyen/te-data/simulation/`. Aucune ligne de contribution n’est ajoutée au journal.

L’installation crée uniquement le profil `te-citoyen` sous la racine standard `~/.hermes`. Si ce nom existe déjà, elle s’arrête. Elle ne modifie ni le profil par défaut ni le modèle d’un autre profil. Les installations Hermès avec une racine personnalisée ne sont pas prises en charge dans cette version.

## Choisir le modèle et démarrer

```sh
hermes -p te-citoyen model
hermes -p te-citoyen
```

Choisissez dans Hermès un fournisseur et un modèle capables d’utiliser les fichiers, le terminal et, si nécessaire, le navigateur. Les identifiants se configurent dans Hermès, jamais dans ce dépôt. Le kit n’impose aucun fournisseur. Les capacités et les éventuels frais dépendent du modèle choisi.

Première demande conseillée :

> Utilise la compétence transparence-europe. Reste en mode local. Lance la démonstration hors ligne et explique la différence entre un plafond, un engagement et le montant consommé. Ne réserve rien.

## Vérifier un dossier réel

Pour partir d’un fichier de mission, consulter le [guide de lecture](verification.md#lire-une-mission). La réservation et le dépôt sont des opérations manuelles du bénévole. Les commandes suivantes concernent uniquement la vérification locale d’une convention Horizon Europe.

1. Télécharger manuellement [le ZIP CSV Horizon Europe depuis le catalogue européen](donnees-europeennes.md) et les exports **CSV anglais** des millésimes utiles depuis [FTS](https://ec.europa.eu/budget/financial-transparency-system/help.html). Garder la date de consultation de chaque pièce. Les liens sont des points de départ à contrôler.
2. Placer les exports dans un dossier privé en dehors de ce dépôt. Conserver le ZIP CORDIS intact. Remplacer les chemins et l’identifiant de l’exemple. Répéter `--fts` par année, dans la limite de deux années par rapport. Pour une exploration limitée à CORDIS, omettre `--fts`, ce qui bloque la validation du dossier.
3. Lire le Markdown, les limites et le JSON de calcul dans le dossier de l’identifiant, puis suivre le [guide de vérification](verification.md).

```sh
python3 kit.py analyse 101217407 --cordis "$HOME/Downloads/cordis-HORIZONprojects-csv.zip" --fts "2024=$HOME/Downloads/2024_FTS_dataset_en.csv" --fts "2025=$HOME/Downloads/2025_FTS_dataset_en.csv"
python3 kit.py check 101217407
python3 kit.py state 101217407
```

Cet exemple produit un brouillon. Le paramètre `--model` consigne le nom réel du modèle utilisé. Pour la remise, fournir aussi les [dates de consultation des sources](verification.md) et respecter les contrôles et les relectures exigés. Pour un nouveau calcul, utilisez `--reanalyse` et consultez le [guide des versions](verification.md#retrouver-les-versions).

## Suivre une session

Après les 39 contrôles hors ligne, `python3 kit.py start` ouvre une session. Consultez les fiches dans `te-data/preuves/` et les indicateurs dans `te-data/stats.md`. Le [guide des indicateurs](mesures.md) précise les dénominateurs et l’import de compteurs réels par dossier. Une mesure absente reste inconnue.

## Mettre à jour

Fermez le profil et sa passerelle, puis sauvegardez vos dossiers de travail hors du dépôt. Dans le dossier cloné :

```sh
git pull --ff-only
python3 install.py --update
python3 install.py --check
python3 kit.py demo
```

Pour une installation ZIP, partez de la nouvelle archive et exécutez les trois commandes Python. La mise à jour remplace uniquement la compétence, le fichier `SOUL.md` du profil dédié et le manifeste d’installation. Elle conserve le modèle, la configuration, le journal, le navigateur, les autres compétences et les préférences. Une modification locale du code géré bloque la mise à jour. Le chemin de sauvegarde de l’ancien code est affiché.

## Confidentialité et limites

- Le code Python du kit traite les exports en local. Le [contrôle CORDIS facultatif](cordis-sparql.md) consulte le graphe EURIO et, seulement avec `--lire-fiche`, la fiche officielle avec le seul identifiant du projet, après activation et sur demande. Le modèle choisi et le navigateur peuvent communiquer avec leurs services. Ne partagez ni exports complets, ni données personnelles, ni identifiants dans la conversation ou dans une issue.
- Le dossier `te-data` contient le rapport, les preuves, le journal et les préférences. Ne le publiez pas. Le filtre de noms est prudent et imparfait. En cas de doute, arrêtez la contribution.
- La commande `python3 kit.py report` produit un bilan local. Une adresse facultative donne un brouillon de courriel. Aucun expéditeur n’est intégré.
- Ce projet indépendant ne représente ni l’Union européenne ni l’équipe de la plateforme. Un écart comptable ne prouve jamais une fraude.

[Guide de vérification](verification.md) · [Tests et maintenance](maintenance.md) · [Crédits et conditions](../NOTICE.md) · [Historique](../CHANGELOG.md)
