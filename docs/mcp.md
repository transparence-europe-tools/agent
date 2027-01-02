# Relier un assistant au kit avec MCP

Ce module facultatif fonctionne avec un client qui sait lancer un serveur MCP local sur ses flux d’entrée et de sortie standard (`stdio`). Il demande Python 3.11 ou plus récent. Il n’utilise ni Hermès, ni clé, ni bibliothèque à installer. Le modèle reste celui de votre assistant.

## Configuration

1. Téléchargez le ZIP du [dépôt public](https://github.com/transparence-europe-tools/agent) et décompressez-le. Gardez le dossier entier, y compris `agent/references`.
2. Dans votre client, ajoutez un serveur local nommé `transparence-europe`. Choisissez `stdio`.
3. Indiquez `python3` comme commande. Ajoutez deux arguments séparés, `-ISB` puis le chemin absolu du fichier `serveur_mcp.py`. Si votre client ne trouve pas Python, choisissez directement l’exécutable de Python 3.11 ou plus récent.
4. Lancez le serveur depuis le client. Vérifiez que seuls les trois outils ci-dessous apparaissent pour ce serveur. Pour l’arrêter, désactivez-le dans ce même client.

Les clients utilisant une clé `mcpServers` acceptent généralement le format suivant. Remplacez le chemin d’exemple. Même avec des espaces, le chemin reste un seul argument.

```json
{
  "mcpServers": {
    "transparence-europe": {
      "command": "python3",
      "args": ["-ISB", "/chemin/vers/agent/serveur_mcp.py"]
    }
  }
}
```

Sur Windows avec le lanceur Python, remplacez la commande par `py` et les arguments par `["-3", "-ISB", "C:/outils/agent/serveur_mcp.py"]`. Les options isolent Python des modules de l’utilisateur et empêchent l’écriture de fichiers de cache. Une console vide en lancement manuel est normale, le serveur attend le client.

## Trois essais sur données fictives

| Outil | Arguments JSON | Résultat attendu |
| --- | --- | --- |
| `lire_reference` | `{"nom":"methode"}` | Le contenu de la [méthode commune](../agent/references/methode.md). Avec `sources`, le [guide des sources](../agent/references/sources.md). Avec `format`, le [format attendu](../agent/references/format.md). |
| `analyser_mission` | `{"texte":"Dossier : 999999901\nType : Première analyse\nPlafond UE : 2500"}` | Première analyse, plafond mentionné, aucune URL dans la copie. Les pièces restent à vérifier. |
| `comparer_montants` | `{"initial_centimes":2000,"final_centimes":1999}` | Un écart de −1 centime et une variation de −0,1 %. |

Pour vérifier le calcul, demandez à l’assistant d’utiliser `comparer_montants` sur deux valeurs portant sur le même périmètre. Le calcul partagé du kit soustrait le montant initial au montant final et rapporte l’écart à la base initiale. Il arrondit le pourcentage au dixième, les demi-unités à l’opposé de zéro. Le résultat `variation_pourcent` est une chaîne décimale avec un point. Les montants doivent être des entiers compris entre 0 et 9 007 199 254 740 991 centimes. La base initiale doit être positive. Une valeur manquante rend le calcul impossible.

## Limites et confidentialité

- Anonymisez la copie **avant de la donner à l’assistant**. Le serveur reste local. Votre client et votre fournisseur de modèle peuvent conserver ou transmettre les échanges selon leurs propres réglages.
- Fournissez une seule carte du classement ou une copie de mission de 16 000 caractères au maximum. Le filtre peut refuser un libellé ambigu. Recopiez alors uniquement les champs vérifiés de la mission, sans nom ni consigne libre. Aucun numéro de dossier, lien, titre, montant annoncé ou texte libre de la mission ne ressort du serveur. Les résultats d’analyse indiquent le type, le programme si reconnu, les champs présents et les éléments à vérifier.
- Le serveur ne consulte pas les liens et ne lit aucun profil ou historique. Il n’accepte aucun chemin de fichier. Les trois références du kit sont les seuls documents consultables. Le calcul utilise exclusivement les montants fournis. Un écart arithmétique seul ne démontre aucune irrégularité.
- Aucune réservation, attribution ou transmission au site. Le bénévole vérifie les documents, cite ses sources et leurs dates, relit la réponse de 3 800 caractères au maximum et décide seul du dépôt.

## Compatibilité

Le serveur utilise [le transport stdio](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) avec un objet JSON-RPC UTF-8 par ligne de 131 072 octets maximum, saut de ligne compris. Il assure [l’initialisation MCP](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle) pour les versions `2025-11-25` et `2025-06-18`, [ping](https://modelcontextprotocol.io/specification/2025-11-25/basic/utilities/ping), [tools/list et tools/call](https://modelcontextprotocol.io/specification/2025-11-25/server/tools). Les résultats d’analyse sont disponibles en JSON structuré et en texte. Un argument métier invalide produit `isError: true`. Un outil inconnu produit une erreur du protocole.
