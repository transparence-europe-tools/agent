# Transparence Europe

Vous voulez vérifier un financement public avec votre assistant habituel ? **[Copiez le prompt sans installation](PROMPT.md)**, puis collez la mission anonymisée. Un exemple fictif montre comment expliquer un écart entre deux estimations.

| Votre situation | Par où commencer |
|---|---|
| Vous utilisez un assistant de conversation | [Prompt prêt à copier](PROMPT.md). Aucun compte supplémentaire, aucune commande. |
| Votre assistant accepte le format Agent Skills | [Compétence portable](skills/transparence-europe/SKILL.md). Téléchargez le ZIP du dépôt, décompressez-le et importez le dossier complet `skills/transparence-europe`, références comprises. |
| Votre application accepte un serveur MCP local | [Guide MCP](docs/mcp.md). Python 3.11 ou plus récent. Lecture des guides, identification d’une mission et comparaison de deux montants. |
| Vous utilisez Hermès Desktop | [Installer le plugin](#installer). Contrôles automatisés des pièces, journal local, versions et relecture. |

Ces parcours partagent [la méthode](agent/references/methode.md), [le choix des sources](agent/references/sources.md) et [le format du site](agent/references/format.md). Le prompt et la compétence portable guident votre travail. Vérifiez vous-même les doublons, les calculs et la longueur du texte. Le serveur MCP ne contacte pas le site. Si vous utilisez le plugin Hermès, il contient déjà sa propre compétence.

## Lire le résultat

Regardez séparément les **sommes**, l’**identité des organismes**, les **dates** et les **pièces**. Un prêt approuvé ne prouve pas que les fonds ont été versés. Une donnée absente reste inconnue. Une anomalie ne prouve aucune fraude. En cas de doute, demandez la pièce qui manque.

Le rapport du site compte au plus 3 800 caractères. Les détails supplémentaires restent disponibles dans la vérification locale. Pour une pièce longue, vous pouvez [extraire une page de PDF](docs/pdf.md) avec son adresse et son numéro. Une page scannée demande une lecture manuelle.

**Vous seul relisez, réservez et déposez.** Ne partagez ni données personnelles ni fichiers complets avec un modèle distant. Les guides et le code ne donnent aucune autorisation de publication.

## Installer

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

## Préparer une mission Horizon Europe

1. Depuis le [catalogue européen](https://data.europa.eu/data/datasets/cordis-eu-research-projects-under-horizon-europe-2021-2027), téléchargez vous-même le **ZIP CSV des projets**. Notez la date, l’heure et le fuseau. Gardez le ZIP sur votre ordinateur. [Trouver le bon fichier](docs/donnees-europeennes.md).
2. Dans **te-citoyen**, donnez la carte du [classement](https://transparence-europe.eu/?lang=fr&view=audit) et le texte de la mission, ou autorisez la lecture de ce dossier précis dans le navigateur. Indiquez le nom du ZIP local et sa date de consultation. Remplacez les valeurs de cet exemple fictif.

   > Analyse cette mission avec projets.zip dans mes téléchargements, consulté le 8 juin 2025 à 14 h 30, heure de Bruxelles. Tu peux consulter le catalogue et les exports financiers de la Commission. Explique les écarts et les pièces manquantes. Ne réserve et ne dépose rien.

3. Si vous souhaitez aussi vérifier les nets et les résultats publiés, ajoutez « Je t’autorise à lire la fiche CORDIS et les pages de résultats de ce projet ». Sans cette autorisation, le [parcours assisté](docs/verification.md#collecter-les-sources-ue) s’arrête au brouillon. Les téléchargements financiers peuvent prendre plusieurs minutes.

Les paiements restent à contrôler dans le **Financial Transparency System de l’UE**. Le service homonyme d’OCHA suit les flux d’aide humanitaire. Un numéro trouvé dans le seul libellé financier reste une piste à confirmer.

## Vérifier les contributions CORDIS

Ce contrôle complémentaire est **désactivé par défaut**. Il permet de comparer les montants bruts du ZIP au service SPARQL de CORDIS et les montants nets à la fiche officielle, organisme par organisme.

1. Dans les réglages du plugin **te-benevoles**, saisissez **oui** dans **Autoriser le contrôle CORDIS**. Enregistrez puis relancez Hermès. Pour désactiver cette fonction, saisissez **non**. Un champ vide conserve le choix actuel.
2. Pour le parcours assisté, ajoutez « Compare aussi les contributions avec SPARQL et la fiche officielle ». Si vous avez déjà le ZIP, indiquez plutôt le numéro du projet et l’emplacement du ZIP CORDIS sur votre ordinateur. Gardez le ZIP hors de la conversation. Demandez par exemple en remplaçant le numéro fictif et le nom du fichier.

   > Vérifie le projet 990000123 avec le ZIP projets.zip dans mes téléchargements. Compare le brut avec SPARQL et le net avec la fiche CORDIS. Indique les montants non vérifiés et cite la fiche. Ne dépose rien.

Chaque comparaison nécessite votre demande. Le programme transmet le numéro du projet à CORDIS en lecture seule. Une couverture SPARQL incomplète entraîne un avertissement et les autres contrôles continuent. Un écart établi ou un net invérifiable exige une vérification humaine avant toute remise. [Comprendre les résultats et les preuves](docs/cordis-sparql.md).

## Refaire un calcul en gardant le premier dossier

Dans **te-citoyen**, indiquez le numéro du dossier et joignez les pièces à vérifier. Demandez par exemple en remplaçant le numéro fictif par celui de votre dossier.

> Réanalyse le dossier 990000123 avec ces pièces. Conserve toutes les versions et compare les deux dernières. Ne dépose rien.

Hermès crée une nouvelle copie avec ses calculs, ses rapports et ses preuves. Le dossier de référence, vos annotations et les décisions de relecture restent en place. Les nouvelles copies excluent vos notes personnelles. Une ancienne référence sans preuve suffisante peut empêcher le recalcul. Pour retrouver vos copies, demandez « Montre-moi les versions du dossier 990000123 ». Un nouveau calcul peut rester bloqué si les pièces ne suffisent pas. [Comprendre les versions](docs/verification.md#retrouver-les-versions).

## Mettre à jour

Fermez le profil **te-citoyen** et sa passerelle, puis sauvegardez vos dossiers de travail. Mettez à jour **te-benevoles** sur la machine et depuis le profil qui a servi à l’installation. Relancez Hermès.

À l’activation, le plugin peut mettre à jour son profil **0.2.0**, **0.3.0-rc1**, **0.3.0-rc2**, **0.4.0-rc1**, **0.4.0-rc2**, **0.5.0-rc1** ou **0.6.0-rc1** si le code et les instructions sont intacts. Il sauvegarde les anciens fichiers du kit et conserve le modèle, le navigateur, les réglages et le journal. Il laisse les dossiers existants en place. Les anciens brouillons doivent être vérifiés avec les nouvelles règles. Si le profil diffère, suivez le [guide de maintenance](docs/maintenance.md#intégration-hermès-desktop) sans supprimer vos données.

Si vous aviez activé le dépôt automatique ou enregistré une ancienne adresse du site, les missions restent bloquées. Vos choix sont conservés. La commande de discussion `/transparence` du profil d’installation signale cette situation. Ne reprenez les missions qu’après avoir choisi de [rétablir le mode local](docs/verification.md#lire-une-mission). Vérifiez ensuite l’adresse de votre bilan dans le plugin.

## Vérifier une mission

1. Dans la [vue agent de Transparence Europe](https://transparence-europe.eu/?lang=fr&view=agent), choisissez une mission. Vous gérez la réservation, sa durée et le dépôt dans le même navigateur. L’agent ne fait aucune de ces démarches.
2. Dans **te-citoyen**, collez le texte de la mission ou joignez son fichier Markdown. Vous pouvez demander « Lis cette mission, vérifie la référence et indique-moi les pièces à réunir. » Un modèle distant peut recevoir vos échanges. Gardez les données personnelles et les exports complets hors du dialogue.
3. Pour Horizon Europe, choisissez le [parcours assisté](#préparer-une-mission-horizon-europe) ou indiquez où vous avez enregistré le ZIP CORDIS et les exports FTS anglais des années utiles. Pour une infrastructure, réunissez le relevé et un extrait de la source primaire justifiant chaque estimation et son unité. Pour une contre-expertise, joignez le signalement initial tel que copié sur le site.
4. Relisez les calculs, les sources et les réserves. Les trois premiers dossiers puis un dossier tiré au sort par série de dix exigent une relecture confirmée avant remise du fichier. Le fichier `lecture.md` commence par les sources. Le fichier `TE-ID.md` suit l’ordre du site. En cas de doute, d’échéance dépassée ou de changement de domaine, arrêtez-vous. Un écart ne prouve jamais une fraude.

Les 39 contrôles sont exécutés localement. L’agent vous remet le fichier ou explique le blocage. Vous seul décidez du dépôt. Vérifiez les doublons sur le site, le journal n’enregistre que l’historique local. Consultez le [guide de vérification](docs/verification.md), la [description du site](docs/site-v2.md) et le [bilan de session](docs/mesures.md).

## Contribuer au projet

Le [dépôt principal](https://github.com/transparence-europe-tools/agent) réunit le moteur, l’installation Desktop et les tests. [Signalez un problème](https://github.com/transparence-europe-tools/agent/issues) avec un exemple fictif. Gardez vos rapports, vos journaux et vos réglages sur votre ordinateur. Pour proposer une correction, consultez le [guide de maintenance](docs/maintenance.md).

## Si le profil n’apparaît pas

Vérifiez que le plugin est activé sur votre machine locale, puis ouvrez un nouveau dialogue. Une installation locale standard d’Hermès Desktop avec les plugins Python est nécessaire. Si Hermès signale que Git manque, suivez son aide d’installation. Si le profil est inconnu, modifié ou supprimé volontairement, ne forcez rien.

Version 0.7.0-rc1 · Installation et migration testées sur des profils temporaires sous macOS. Aucun dépôt en ligne testé. Projet bénévole indépendant de l’Union européenne et des gestionnaires de la plateforme.

[Guide de vérification](docs/verification.md) · [Tests](docs/premiers-essais.md) · [Méthode Vigilance](docs/ecarts-vigilance.md) · [Maintenance](docs/maintenance.md) · [Crédits](NOTICE.md)
