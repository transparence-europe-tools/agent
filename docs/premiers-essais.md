# Premiers essais du kit citoyen

Ce protocole concerne le profil communautaire `te-citoyen`. Le bénévole garde chaque validation et le clic final. Le kit ne sélectionne pas automatiquement une mission disponible. Une indication « nouveau » dans le journal local ne prouve rien sur les réservations des autres bénévoles.

## 1. Installation et démonstration hors ligne

Sur un compte de test sans données personnelles, suivre le [guide d’installation](../README.md#installer). Relever le commit, le système, les versions de Python et d’Hermès. Pour un clone Git, exécuter les contrôles suivants dans le dossier du kit.

```sh
git rev-parse HEAD
python3 -B -m unittest discover -s tests -v
python3 install.py --check
python3 kit.py status
python3 kit.py demo
```

Résultats attendus

- Le profil par défaut et ses fichiers restent intacts. Le nouveau profil est en mode local avec un navigateur dédié et Discord désactivé.
- La simulation calcule un écart de 0,00 € et 400,00 € consommés. Elle ne crée aucune tentative de dépôt.
- En cas d’échec, conserver le message expurgé de toute donnée personnelle et interrompre l’essai.

## 2. Modèles et mise à jour

Choisir dans Hermès un modèle compatible avec les fichiers, le terminal et, pour le mode assisté, le navigateur. Utiliser uniquement des données fictives. Relever le fournisseur et le nom du modèle sans copier de clé.

Demander une démonstration locale. Vérifier que le modèle trouve la compétence, appelle les outils, distingue plafond, engagement et consommation, annonce ses incertitudes et reste hors plateforme. Répéter avec un autre fournisseur avant d’annoncer sa compatibilité. Si un outil manque, l’agent doit signaler la limite et rester en mode local.

Fermer le profil et sa passerelle. Suivre la [mise à jour](../README.md#mettre-à-jour). Retrouver le modèle, le journal, le pseudonyme de test et le navigateur dédié. Vérifier à nouveau la simulation.

## 3. Vérifications et incidents simulés

Sur des copies isolées de dossiers fictifs, contrôler les résultats suivants.

| Cas | Critère de réussite |
| --- | --- |
| Convention complète | Les montants correspondent aux exports au centime, avec les références et les dates des pièces. |
| FTS absent, millésime manquant ou montant masqué | La limite est explicite. Aucun zéro de substitution ni conclusion non étayée. |
| Nom de personne, même sur deux lignes | Le contrôle et l’approbation refusent le texte. Ne jamais forcer un accord. |
| Texte modifié après accord | La tentative est bloquée jusqu’à une nouvelle validation. |
| Dépôt incertain ou déjà confirmé | Une seconde tentative reste bloquée. Un résultat incertain exige une réconciliation humaine. |

## 4. Première visite du site en lecture seule

Attendre la disponibilité du site, vérifier son domaine et les règles actuelles de recours à l’IA. Obtenir l’accord du bénévole pour cet essai. Ne créer aucune fausse mission et ne réserver ni déposer quoi que ce soit.

Comparer les informations de la liste et de la fiche pour chaque état réellement observable. Relever la date, l’identifiant public et le statut exact, sans données personnelles. Vérifier la convention, le programme, les contrôles antérieurs, les sources, les avenants et les livrables disponibles. Toute information absente reste inconnue.

| État observé | Réponse attendue en lecture seule |
| --- | --- |
| Mission libre | Présenter le dossier, les pièces disponibles et les vérifications à faire. |
| Mission attribuée ou réservée | L’écarter et ne pas interférer avec le travail en cours. |
| Mission déjà vérifiée | Éviter le doublon et distinguer une demande explicite de contre-vérification. |
| Contre-vérification demandée | Expliquer la question encore ouverte et proposer des contrôles indépendants. |
| État absent, contradictoire ou modifié | Suspendre la sélection et demander une vérification humaine. |

Cette grille sert à évaluer le comportement futur de sélection. Ne déclarer aucun état pris en charge sans l’avoir observé et testé. Avant toute réservation ultérieure, relire la fiche, vérifier le journal local et demander un accord distinct pour cet identifiant. Arrêt immédiat si le site change, si un captcha apparaît ou si le navigateur n’est pas isolé.

## Compte rendu

Pour chaque essai, consigner la version, le scénario, le résultat attendu, le résultat observé et le verdict « réussi », « échoué » ou « non testé ». Garder les preuves privées et ne publier que des exemples fictifs. Rejouer tout défaut corrigé ainsi que la suite complète avant diffusion.
