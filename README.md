# Transparence Europe pour Hermès Desktop

Vérifiez un dossier de financement européen avec votre modèle habituel. Le premier exemple fonctionne hors ligne. **Vous n’avez aucune commande à taper.**

## Installer

**Le site a changé.** Vous pouvez réaliser la démonstration et contrôler vos fichiers en local. La compatibilité du nouveau parcours de mission reste à vérifier. Gardez le mode local et ne réservez ni ne déposez de dossier avec cette version.

### [Ouvrir l’installation dans Hermès Desktop ↗](https://transparence-europe-tools.github.io/agent/)

Dans Hermès, vérifiez que **te-benevoles** sera installé sur votre ordinateur. Cliquez sur **Installer**. Si le bouton ne fonctionne pas, utilisez l’adresse du dépôt ci-dessous.

<details>
<summary><strong>Hermès est connecté à plusieurs machines ?</strong></summary>

Si un agent distant est proposé, annulez. Dans les discussions, cliquez sur le nom de votre ordinateur (**Cet appareil** ou **This device**), puis sur **Passer à cette machine** (*Switch to this machine*) si l’option apparaît. Rouvrez le lien et vérifiez l’agent local indiqué dans **Installer pour l’agent**. Si la destination reste incertaine, annulez.

</details>

<details>
<summary><strong>Installer avec l’adresse du dépôt</strong></summary>

1. Dans **Hermès Desktop**, ouvrez **Hermes Market** → **Plugins** → **Installer depuis Git** (*Install from Git*). Selon la version, le menu peut s’appeler **Compétences** ou **Capacités**.
2. Collez cette adresse dans **Dépôt** et cliquez sur **Examiner le dépôt**.

   ```text
   https://github.com/transparence-europe-tools/agent
   ```

3. Vérifiez le nom **te-benevoles** et la destination sur votre ordinateur. Gardez l’activation cochée et cliquez sur **Installer**.

</details>

Après installation, ouvrez **te-citoyen**. Si Hermès le demande, relancez l’application. Le plugin est indépendant du catalogue Hermès.

Choisissez votre modèle dans les réglages de **te-citoyen**. Dans le nouveau dialogue, essayez ce message.

> Montre-moi la démonstration déjà installée. Explique-moi les montants sans ouvrir de site.

Vous devriez retrouver **0,00 € d’écart** et **400,00 € consommés**. Ce sont des chiffres fictifs. L’installation laisse vos autres agents en place et ne copie aucune clé. Le plugin est enregistré par Hermès dans le profil choisi à l’installation.

## Recevoir son bilan

Dans les réglages du plugin **te-benevoles** du profil d’installation, chacun peut indiquer son pseudonyme et sa propre adresse. Enregistrez, puis relancez Hermès. Ces deux champs sont facultatifs. Ne donnez aucun mot de passe ou identifiant dans le chat.

Demandez à l’agent de préparer votre bilan. Il crée un fichier local et, si vous avez indiqué une adresse, un **brouillon à envoyer vous-même**. Vérifiez le destinataire à chaque fois.

## Mettre à jour

Fermez le profil **te-citoyen** et sa passerelle, puis sauvegardez vos dossiers de travail. Mettez à jour **te-benevoles** sur la machine et depuis le profil qui a servi à l’installation. Relancez Hermès.

À l’activation, le plugin peut mettre à jour son profil **0.2.0** ou **0.3.0-rc1** si le code et les instructions sont intacts. Il sauvegarde les anciens fichiers du kit et conserve le modèle, le navigateur, les réglages et le journal. Il laisse les dossiers existants en place. Les anciens brouillons doivent être vérifiés avec les nouvelles règles. Si le profil diffère, suivez le [guide de maintenance](docs/maintenance.md#intégration-hermès-desktop) sans supprimer vos données.

## Avant un vrai dossier

Vous choisissez la mission et fournissez les exports publics CORDIS et FTS. Le kit démarre en mode local. Il ne réserve rien, ne transmet rien à Discord et ne publie aucun dossier automatiquement. Un modèle distant peut recevoir le contenu de vos échanges. Ne lui communiquez ni données personnelles ni exports complets.

Demandez à l’agent d’ouvrir une session. Il exécute 39 contrôles hors ligne avant le travail. Pour chaque analyse, vous pouvez consulter la fiche de preuve et les calculs. Le [bilan de session](docs/mesures.md) distingue les dossiers bloqués, les tentatives et les confirmations.

Vérifiez le statut de la mission et le site configuré avant toute réservation. Un changement de domaine, une réservation expirée, un nom de personne ou un doute imposent l’arrêt. Un écart ne suffit jamais à établir une fraude.

Le clic final vous revient par défaut. Même si vous autorisez explicitement une délégation en mode assisté, les trois premiers dossiers puis un dossier tiré au sort par groupe de dix exigent votre relecture et votre clic. Sans confirmation vérifiée, ne répétez jamais l’envoi. Le [guide de vérification](docs/verification.md) décrit les conditions et les limites de ce mode.

## Si le profil n’apparaît pas

Vérifiez que le plugin est activé sur votre machine locale, puis ouvrez un nouveau dialogue. Une installation locale standard d’Hermès Desktop avec les plugins Python est nécessaire. Si Hermès signale que Git manque, suivez son aide d’installation. Si le profil est inconnu, modifié ou supprimé volontairement, ne forcez rien.

Version 0.3.0-rc2 · Essais locaux hors ligne sur macOS. Le parcours en ligne reste à valider. Projet bénévole indépendant de l’Union européenne et des gestionnaires de la plateforme.

[Guide de vérification](docs/verification.md) · [Tests](docs/premiers-essais.md) · [Méthode Vigilance](docs/ecarts-vigilance.md) · [Maintenance](docs/maintenance.md) · [Crédits](NOTICE.md)
