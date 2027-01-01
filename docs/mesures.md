# Suivre une session de travail

Ouvrir une session avec `python3 kit.py start`. Les commandes suivantes partagent
la même session jusqu’au prochain `start`, même après fermeture du terminal.
La première session inclut l’historique local antérieur. Son heure de début
reste inconnue. Ouvrir une session ne remet aucun dossier en attente à zéro.

`python3 kit.py report` régénère deux vues dans le répertoire local `te-data`.

- `journal.json` détaille les événements, avis, blocages et mesures de chaque
  dossier par session. Les numéros de séquence sont propres à chaque table.
  Les codes de blocage décrivent le contrôle concerné. Pour les événements
  anciens sans motif enregistré, la cause reste inconnue.
- `stats.md` donne les effectifs et taux par session et en cumul, puis les
  tokens déclarés par dossier. Les deux fichiers restent locaux. Chaque
  fichier est remplacé individuellement par renommage atomique. En cas
  d’interruption entre les deux écritures, relancer `report` à partir du
  journal SQLite, sans reproduire les actions.

## Lire les indicateurs

Chaque dossier compte une fois par indicateur sur la période choisie.
Le cumul est recalculé sur tout l’historique. Additionner les sessions
compterait plusieurs fois un dossier repris le lendemain.

| Indicateur | Numérateur | Dénominateur |
| --- | --- | --- |
| Blocage | Dossiers ayant rencontré au moins un blocage, même résolu | Dossiers ayant un événement, un avis ou un blocage |
| Confirmation | Dossiers avec confirmation déclarée | Dossiers ayant un événement « non confirmé » ou « confirmé » |
| Concordance | Dossiers dont le dernier avis de l’échantillon est « oui » | Dossiers avec au moins un avis « oui » ou « non » de l’échantillon |

Les taux sont exprimés en pourcentage, arrondis à deux décimales. Un
dénominateur nul donne `null` dans le JSON et « inconnu » dans le rapport.
Un dossier uniquement renseigné pour ses tokens reste hors du taux de blocage.

L’état « indéterminé » précède le clic. Il ne prouve aucun envoi. Une
confirmation directe vaut aussi déclaration d’envoi. Si le clic et la
confirmation sont déclarés dans deux sessions différentes, chaque session
compte le dossier parmi les envois déclarés. Le cumul le compte une seule
fois. Ces indications reposent sur les déclarations locales et le contrôle d’un relevé du navigateur. Les désaccords sont des blocages. Les refus avant le traitement, notamment un échec du prévol, ne créent pas de dossier.

Les avis initiaux sont exclus de la concordance de l’échantillon 1 sur 10.
Si le relecteur change d’avis, `desaccords` dénombre les dossiers encore
en désaccord selon le dernier avis de la période. `desaccords_historiques`
dénombre ceux ayant reçu au moins un avis négatif dans cet échantillon.
Chaque avis reste visible dans le journal.

## Saisir les compteurs de tokens

Reporter les compteurs mesurés pour **un seul appel** attribuable au dossier.
Exemple fictif pour le dossier 99001, avec 300 entrées dont 40 en cache et
30 sorties.

```sh
python3 kit.py tokens 99001 --usage-id exemple-001 --input 300 --cached 40 --output 30
```

Cet appel représente 260 tokens d’entrée hors cache et 330 tokens au total.
Le cache est déjà inclus dans les entrées. Les éventuels tokens de raisonnement
déjà compris dans les sorties ne sont pas ajoutés une deuxième fois.

- Utiliser un identifiant opaque et unique par appel, sans nom, adresse ou
  secret. Une répétition identique est ignorée, même après un changement de
  session. Réutiliser l’identifiant avec des valeurs différentes est refusé.
- Omettre les compteurs indisponibles. Saisir zéro uniquement si le compteur
  indique effectivement zéro. Au moins un compteur est nécessaire. La somme
  d’une colonne incomplète reste inconnue. Les entrées et sorties suffisent
  pour calculer le total même si la part en cache est inconnue.
- Laisser la consommation inconnue quand les relevés disponibles couvrent
  plusieurs dossiers sans ventilation fiable. Les appels omis ne peuvent pas
  être détectés. Les totaux portent uniquement sur les relevés saisis.

Le kit ne lit aucun compte fournisseur. Ces données ne permettent pas
d’établir une facture ou de déduire une économie sans mesure comparable
sur les mêmes dossiers.

## Importer une mesure locale

Préférer le petit objet des compteurs d’un seul appel. Le kit reconnaît les paires `input_tokens` et `output_tokens` ou `prompt_tokens` et `completion_tokens`, directement ou sous `usage`. Le compteur de cache peut figurer dans `input_tokens_details.cached_tokens` ou `prompt_tokens_details.cached_tokens`. Un total incompatible est refusé. Si le fournisseur additionne le cache à part, vérifier la convention et saisir les compteurs normalisés manuellement.

```sh
python3 kit.py tokens 99001 --usage-id exemple-002 --usage-file compteurs.json
```

Le fichier doit rester local. Ne jamais y inclure de clé ni de conversation. Le journal conserve les nombres et une empreinte de l’identifiant pour éviter les doublons. Pour comparer deux méthodes, utiliser les mêmes dossiers fictifs et la même définition des compteurs.
