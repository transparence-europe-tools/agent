# Historique

## 0.7.0-rc1

Retours des bénévoles du 2 janvier 2027.

- **Accès au kit.** Ajouter le [prompt autonome](PROMPT.md), une [compétence portable](skills/transparence-europe/SKILL.md) et un [serveur MCP local](docs/mcp.md) en lecture et calcul. Les quatre parcours, Hermès inclus, partagent trois références contrôlées par les tests. Préserver les réglages et les dossiers lors de la migration du plugin depuis la 0.6.
- **Lecture des résultats.** Réduire les consignes principales et charger les détails à la demande. Classer les écarts dans la sortie locale et dans le rapport v6 selon la place disponible, sans retirer de preuve. Ajouter l’[extraction facultative d’une page de PDF](docs/pdf.md) avec provenance, page physique, dates et empreintes.
- **Sources européennes.** Partir de [data.europa.eu](docs/donnees-europeennes.md). Le bénévole fournit le ZIP des projets, le moteur vérifie la notice et l’empreinte. Aucun téléchargement automatique de /data/ sur CORDIS. Les pages du projet exigent désormais `--lire-fiche`. Réserver les requêtes EURIO bornées au croisement facultatif des contributions brutes. Vérifier les nets sur la fiche et les paiements dans le FTS de l’UE.
- **Méthode communautaire.** Adapter le [choix des sources](agent/references/sources.md) avec [attribution CC BY 4.0](NOTICE.md). Distinguer approbation et décaissement, FTS de l’UE et FTS d’OCHA. Refuser les entrées mal typées et les preuves invalides. Signaler un calcul manquant comme non vérifié, même si les relevés sont identiques.

Le dépôt reste manuel. Les tests utilisent des cas fictifs.

## 0.6.0-rc1

- Préparer un dossier Horizon Europe à partir de la carte et du texte de mission. Télécharger les exports officiels sur demande et vérifier les dates et les empreintes.
- Rechercher les références financières dans le libellé si le numéro de projet manque. Garder ces pistes à part et exiger leur confirmation.
- Inclure au brouillon les résultats déclarés et les livrables recensés par CORDIS. Signaler les divergences de statut.
- Accepter la mise à jour depuis un profil intact créé par la version 0.5.0-rc1 du plugin. Préserver les dossiers, le modèle et le choix du contrôle SPARQL.

## 0.5.0-rc1

- Vérifier les contributions brutes du ZIP avec SPARQL et les contributions nettes sur la fiche CORDIS. Le contrôle est désactivé par défaut et disponible sur demande depuis Hermès Desktop.
- Signaler les données SPARQL manquantes sans bloquer le dossier. Conserver les différences établies pour examen.
- Vérifier les montants des infrastructures dans un extrait de source, leurs preuves et les doublons. Accepter le signalement initial copié pour une contre-expertise.
- Renforcer le contrôle des noms, des liens et des dates. Exclure les annotations personnelles des nouvelles archives et demander les relectures obligatoires avant remise.
- Migrer les profils intacts créés par le plugin 0.4.0-rc2 et conserver les préférences du bénévole.

## 0.4.0-rc2

- Conserver les dossiers et les preuves au fil des réanalyses, y compris les annotations apportées au dossier de référence.
- Lister les versions et vérifier les empreintes avant toute nouvelle copie.
- Prendre en charge la mise à jour des profils créés par le plugin 0.4.0-rc1.

## 0.4.0-rc1

- Importer une mission texte ou Markdown depuis la vue agent officielle. Réserver et déposer restent deux actions humaines.
- Rapprocher les arrondis plausibles par référence FTS avec un résidu signé, en préservant les autres blocages.
- Vérifier les renvois chiffrés, les sources, leur date, leur version et la confiance justifiée.
- Produire les deux ordres de lecture, recalculer les variations et comparer les signalements après une analyse indépendante.
- Utiliser le lanceur local compatible Python 3.11 et versions ultérieures.
- Conserver le parcours d’installation Desktop et reconnaître les profils 0.3.0-rc2. Les réglages incompatibles bloquent les missions sans être modifiés.

## 0.3.0-rc2

- Sur macOS et Linux, le lanceur choisit un Python compatible avant le prévol. Il ne télécharge rien et s’arrête si aucun interpréteur compatible n’est disponible.
- Les profils intacts 0.2.0 et 0.3.0-rc1 créés par le plugin sont reconnus lors de la mise à jour.
- La procédure signale le changement de site et conserve les essais en local.

## 0.3.0-rc1 · 1er janvier 2027

- Le profil contrôle le site, la durée de réservation, les noms, les sources et les dossiers à relire. La délégation du clic reste désactivée par défaut.
- Le moteur exécute les 39 contrôles locaux décrits dans [la comparaison avec Vigilance](docs/ecarts-vigilance.md).
- Des fiches de preuve accompagnent le calcul. Le contrôle final vérifie le texte et les éventuels doublons. Une tentative sans confirmation bloque le renvoi.
- Le journal JSON et le bilan de session distinguent les blocages, les relectures et les confirmations.
- Le plugin Desktop teste la simulation en silence et met à jour les profils 0.2.0 intacts créés par ce plugin.

## 0.2.0 · 1er janvier 2027

Hermès Desktop peut installer le profil bénévole depuis une seule adresse Git. Le plugin vérifie un exemple hors ligne avant de créer le profil. Le pseudonyme et le destinataire facultatif se règlent dans Hermès.

Le contrôle et la validation refusent les noms potentiels répartis sur plusieurs lignes. Les libellés reconnus peuvent également être répartis sur plusieurs lignes.

## 0.1.0 · 1er janvier 2027

Première version privée pour essai. Installation dédiée, modèle choisi dans Hermès, démonstration hors ligne, rapprochement Horizon Europe et FTS, relevé des pièces, brouillon Markdown, validation humaine, journal des tentatives et rapport local. Référence documentaire Vigilance 1.7.11.

La compatibilité de la plateforme en ligne, les fournisseurs de modèles et les environnements autres que macOS restent à valider avant de les annoncer comme pris en charge.
