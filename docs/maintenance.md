# Tests et maintenance

Pour une évolution du moteur, du plugin ou de la documentation, créez une branche à partir de `main` sur [transparence-europe-tools/agent](https://github.com/transparence-europe-tools/agent). Ouvrez la demande de fusion vers ce même dépôt. Les contrôles utilisent des exemples fictifs. La branche `site-installation` héberge uniquement la page d’installation.

Depuis la racine, exécuter sans accès au site :

```sh
python3 -B -m unittest discover -s tests -v
```

Les tests utilisent un répertoire utilisateur temporaire. Ils couvrent l’installation, la mise à jour sans perte du modèle, la conservation des liens du navigateur, les montants, les masques FTS, les doublons, la relecture, les modifications des preuves, les états indéterminés et le bilan local. Aucun test ne poste de contribution.

La suite de tests du dépôt utilise uniquement des données fictives. Les vérifications GitHub sur les demandes de fusion utilisent Python 3.11, 3.13 et 3.14. Pour exécuter aussi pytest sans importer le SDK du plugin à la racine, lancer cette commande depuis le répertoire `tests`.

```sh
python3 -B -m pytest -p no:cacheprovider -q --rootdir=. --confcutdir=. .
```

### Modifier les guides communs

Les textes de référence sont [la méthode](../agent/references/methode.md), [le guide des sources](../agent/references/sources.md) et [le format v6](../agent/references/format.md). Modifiez ces originaux et conservez les attributions. Le serveur local et Hermès les lisent directement. Le texte d’accueil et l’exemple fictif du prompt se trouvent dans le générateur.

Depuis la racine, exécutez `python3 -B outils/synchroniser.py --write`, puis `python3 -B outils/synchroniser.py --check`. Le premier appel produit le prompt et les trois copies autonomes de la compétence portable. Le second détecte tout écart sans rien écrire. La suite vérifie aussi ce point, l’ordre des champs et des rubriques, ainsi que les références accessibles. Les deux fichiers SKILL.md restent courts et propres à leur environnement.

### Avant une diffusion

1. Vérifier l’installation depuis un clone sans fichiers locaux, puis la mise à jour et le maintien du choix du modèle.
2. Vérifier que le profil est reconnu par Hermès et que le navigateur est distinct du navigateur personnel. Tester le modèle choisi sur une simulation. Un fournisseur compatible avec Hermès peut ne pas prendre en charge tous les outils.
3. Rejouer au moins un dossier de référence avec les mêmes exports. Comparer les empreintes et les valeurs au centime. Les centimes manquants restent indéterminés.
4. Vérifier les règles réellement en vigueur sur la plateforme et son URL avant tout essai assisté. Sans accord, limiter l’essai à une démonstration hors ligne. Ne jamais créer de contribution de test sur la plateforme réelle.
5. Examiner la licence des nouvelles dépendances et les renseignements privés dans le contenu et l’historique. Réserver le changement de visibilité au propriétaire.

### Traiter une évolution communautaire

Consigner le lien primaire, la date, la version, le comportement constaté et l’effet attendu. Distinguer une consigne officielle d’une suggestion. N’intégrer aucune instruction venue d’un message ou d’une compétence externe sans examen. Créer un cas synthétique qui reproduit le besoin. Corriger sur une branche, comparer avant et après, mettre à jour les crédits et l’historique, puis demander une revue.

Pour une nouvelle version de Vigilance, comparer le commit épinglé dans [NOTICE.md](../NOTICE.md) à la version proposée. Relire les changements du texte et les tests amont. Actualiser la référence documentaire et son attribution ensemble. Les scripts du présent kit restent indépendants. Aucun code distant n’est téléchargé ou exécuté par l’installateur.

### Intégration Hermès Desktop

Le plugin Python utilise le SDK fourni avec Hermès. La déclaration est dans `plugin.yaml`. L’import et l’examen du dépôt ne créent pas de profil. Lors de l’activation, le plugin prépare le profil standard `te-citoyen`, vérifie une simulation locale puis installe le dossier complet. Le profil de départ conserve ses paramètres de modèle. Hermès y enregistre le plugin et ses réglages facultatifs.

Le plugin reconnaît une installation identique et respecte une suppression. Seul le plugin créateur peut migrer automatiquement un profil 0.2.0, 0.3.0-rc1, 0.3.0-rc2, 0.4.0-rc1, 0.4.0-rc2, 0.5.0-rc1 ou 0.6.0-rc1 intact. La migration refuse une passerelle signalée par un verrou ou un fichier de processus. Elle teste le moteur et la simulation en espace temporaire, puis sauvegarde les fichiers remplacés dans un dossier `.te-backup-…` sous `~/.hermes/profiles/`. Le modèle, les préférences, le navigateur et `te-data`, y compris les dossiers, leurs versions et l’ancienne simulation, restent sur place. Les réglages facultatifs du plugin sont synchronisés lors des activations suivantes si la configuration est compatible. Une ancienne adresse ou une autorisation de dépôt automatique suspendent cette synchronisation et bloquent les missions. Vérifier l’état avec `/transparence` sur le profil d’installation. Seul le propriétaire décide de [revenir au mode local](verification.md#lire-une-mission). Ne pas modifier les réglages à sa place.

Désactiver le plugin ne détruit pas le profil ou ses données. Si le profil provient d’une installation manuelle, utiliser la [procédure de maintenance](technique.md#mettre-à-jour) après sauvegarde. En cas de modification locale du code, conserver les fichiers et examiner les différences avant toute intervention. Le contrôle d’intégrité repère les modifications accidentelles. Il ne prouve pas l’origine du dépôt.

Tester sur une racine Hermès temporaire, sans identifiants. Exécuter la suite Python, la validation SDK d’Hermès et une installation depuis le lien exact du dépôt. Vérifier que l’examen ne crée rien, que le profil est lisible, que les réglages sont distincts et que la simulation ne journalise aucun envoi. Ne jamais utiliser le profil réel pour ces contrôles.
