# Historique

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
