# Transparence Europe pour Hermès Desktop

Vérifiez un dossier de financement européen avec votre modèle habituel. Le premier exemple fonctionne hors ligne. **Vous n’avez aucune commande à taper.**

## Installer

### [Ouvrir l’installation dans Hermès Desktop ↗](https://transparence-europe-tools.github.io/agent/)

Cliquez sur le bouton de la page, puis confirmez **Installer** dans Hermès. Si l’ouverture directe est indisponible, utilisez l’adresse ci-dessous.

<details>
<summary><strong>Installer avec l’adresse du dépôt</strong></summary>

1. Dans **Hermès Desktop**, ouvrez **Compétences** (ou **Capacités**) → **Plugins** → **Installer depuis Git**.
2. Collez cette adresse dans **Dépôt** et cliquez sur **Examiner le dépôt**.

   ```text
   https://github.com/transparence-europe-tools/agent
   ```

3. Vérifiez que le plugin s’appelle **te-benevoles**. Gardez l’activation cochée et cliquez sur **Installer**.

</details>

Après installation, ouvrez **te-citoyen**. Si Hermès le demande, relancez l’application. Le plugin est indépendant du catalogue Hermès.

Choisissez votre modèle dans les réglages de **te-citoyen**. Dans le nouveau dialogue, essayez ce message.

> Montre-moi la démonstration déjà installée. Explique-moi les montants sans ouvrir de site.

Vous devriez retrouver **0,00 € d’écart** et **400,00 € consommés**. Ce sont des chiffres fictifs. L’installation laisse vos autres agents en place et ne copie aucune clé. Le plugin est enregistré par Hermès dans le profil choisi à l’installation.

## Recevoir son bilan

Dans les réglages du plugin **te-benevoles** du profil d’installation, chacun peut indiquer son pseudonyme et sa propre adresse. Enregistrez, puis relancez Hermès. Ces deux champs sont facultatifs. Ne donnez aucun mot de passe ou identifiant dans le chat.

Demandez à l’agent de préparer votre bilan. Il crée un fichier local et, si vous avez indiqué une adresse, un **brouillon à envoyer vous-même**. Vérifiez le destinataire à chaque fois.

## Avant un vrai dossier

Vous choisissez la mission et fournissez les exports publics CORDIS et FTS. Le kit démarre en mode local. Il ne réserve rien, ne transmet rien à Discord et ne publie aucun dossier automatiquement. Un modèle distant peut recevoir le contenu de vos échanges. Ne lui communiquez ni données personnelles ni exports complets.

Vérifiez le statut de la mission sur la plateforme. Une redirection hors de transparence-europe.eu, une suspension des réservations, un nom de personne ou un doute imposent l’arrêt. Un écart ne suffit jamais à établir une fraude.

## Si le profil n’apparaît pas

Vérifiez que le plugin est activé sur votre machine locale, puis ouvrez un nouveau dialogue. Une installation locale standard d’Hermès Desktop avec les plugins Python est nécessaire. Si Hermès signale que Git manque, suivez son aide d’installation. Si le profil existe déjà ou a été volontairement supprimé, ne forcez rien. Le plugin ne remplace pas vos fichiers.

Version 0.2.0 · Testée avec Hermès 1.1.2 sur macOS. Projet bénévole indépendant de l’Union européenne et des gestionnaires de la plateforme.

[Guide de vérification](docs/verification.md) · [Tests](docs/premiers-essais.md) · [Maintenance](docs/maintenance.md) · [Crédits](NOTICE.md)
