# Vérifier un projet Horizon Europe

Le [catalogue européen des projets Horizon Europe](https://data.europa.eu/data/datasets/cordis-eu-research-projects-under-horizon-europe-2021-2027) est le point de départ. Ce parcours couvre le programme Horizon Europe, de 2021 à 2027. Pour un autre programme ou une infrastructure, choisir les pièces propres au dossier.

## Fournir le ZIP en trois étapes

1. Dans le catalogue, choisir la distribution **CSV des projets** intitulée `cordis-HORIZONprojects-csv.zip`. Les distributions des rapports, publications et livrables sont différentes. Télécharger le ZIP soi-même, sans le décompresser. Garder le lien du catalogue et noter la date et l’heure exactes de consultation avec le fuseau.
2. Indiquer au kit local le chemin du ZIP et fournir la copie de la mission après retrait de toute annotation personnelle. Conserver les exports complets sur son ordinateur, hors de la conversation et des services du modèle.
3. Demander un contrôle du dossier en précisant les lectures autorisées. Si une date, un montant ou une preuve manque, le signaler et conserver le dossier en relecture. Le bénévole garde la main sur toute réservation et tout dépôt.

Exemple de demande à un assistant **local**, pour une mission fictive.

> Analyse la copie de mission 999999999 avec le ZIP des projets que je fournis. Je l’ai consulté le 8 juin 2025 à 14 h 30, heure de Bruxelles. Tu peux consulter la notice sur data.europa.eu et les exports financiers officiels de la Commission. Conserve les empreintes et les dates. Ne lis aucune page du projet, ne réserve et ne dépose rien.

Pour les utilisateurs du lanceur installé, la même demande s’écrit ainsi. Remplacer les chemins et l’horodatage fictif par les valeurs réelles.

```sh
python3 kit.py analyser-mission mission.txt --sources-ue \
  --cordis cordis-HORIZONprojects-csv.zip \
  --consulted-at 2025-06-08T14:30:00+02:00
```

Dans `analyser-mission`, l’heure fournie concerne le ZIP. Une empreinte SHA-256 locale est calculée et contrôlée lors de la copie. Si une empreinte de référence du même fichier est disponible, la fournir avec `--cordis-sha256` pour imposer la comparaison. Toute différence provoque l’arrêt. La notice consultée ne donnait pas de somme de contrôle de l’éditeur. L’empreinte locale permet de retrouver la version utilisée, sans certifier à elle seule son origine.

Un ZIP déjà importé et intègre peut être réutilisé en omettant les paramètres d’import pendant moins de six heures, le même jour UTC. Le cache garde l’heure de consultation initiale. Après expiration, fournir à nouveau le fichier et sa date réelle. En cas d’erreur, le kit ne recherche jamais le ZIP à la place du bénévole.

## Choisir les lectures du dossier

| Option | Ce que le kit lit | Ce qu’il reste à vérifier |
| --- | --- | --- |
| `--sources-ue` | La notice JSON du jeu, le ZIP local et les [exports financiers de la Commission](https://ec.europa.eu/budget/financial-transparency-system/help.html) pour l’année de signature et, si nécessaire, ses voisines. | Sans consultation des pages du projet, les contributions nettes ne peuvent pas être recoupées et les livrables restent à vérifier. La remise est bloquée. |
| `--lire-fiche` | Pour le seul identifiant demandé, la fiche CORDIS, le rapport périodique et le catalogue de résultats. Aucun lien de ces pages n’est suivi. | Le catalogue peut citer un livrable en l’absence de preuve de réception finale. Les dates, avenants et pièces manquantes restent à vérifier. |
| `--sparql` | Sur demande et si la préférence locale est active, les données structurées du projet et des rôles via [EURIO](https://cordis.europa.eu/about/sparql). | Comparer le brut par organisme et rôle. Une couverture partielle reste explicite. Consulter le [guide SPARQL](cordis-sparql.md) pour les limites et le cache. |

Le montant maximal de l’UE, le coût du projet et les contributions individuelles ont des significations distinctes. Ne pas additionner à nouveau le total du projet après une jointure avec les partenaires. Vérifier les engagements et consommations dans le **Financial Transparency System** de l’UE. Le **Financial Tracking Service** d’OCHA concerne le financement humanitaire. Un montant consommé ne prouve pas un paiement définitif.

Le parcours manuel `analyse` reste utilisable sans réseau avec les exports fournis. Dans cette commande historique, `--consulted-at` se rapporte à la consultation de la fiche officielle. Conserver séparément la provenance et l’heure du ZIP.

## Origine et limites des données

Le 2 janvier 2027, la [notice officielle de distribution](https://data.europa.eu/api/hub/search/datasets/cordis-eu-research-projects-under-horizon-europe-2021-2027) renvoyait les ZIP vers le répertoire `/data/` de CORDIS. Le [fichier robots.txt](https://cordis.europa.eu/robots.txt) exclut ce répertoire. Le kit n’automatise aucun accès à ce chemin, même lorsque le cache a expiré ou qu’une adresse est présente dans une réponse.

L’[API de métadonnées du portail](https://data.europa.eu/api/hub/search/) fournit la notice du jeu. La collecte effectue une seule requête GET HTTPS vers cette adresse fixe, avec une limite de 512 Kio et un délai de 18 secondes. Elle refuse les redirections, les réponses incomplètes et les distributions ambiguës. Seuls les identifiants attendus, les adresses fixes, l’empreinte et l’instant de consultation sont retenus. Une notice indisponible ou incohérente suspend la remise. Le numéro de version d’une notice, la date du ZIP et la date de consultation de la fiche peuvent différer.
