# Préparer le Markdown de relecture

Suis le [gabarit du site](https://transparence-europe.eu/?lang=fr&view=agent) v6. Si le bénévole fournit un format différent, signale la différence pour vérification. Nom du fichier UTF-8 `TE-IDENTIFIANT.md`. Maximum 3 800 unités UTF-16, retours à la ligne compris. Si tu ne peux pas compter, demande une vérification locale. Raccourcis uniquement la prose. Conserve les preuves et les réserves. Si le rapport ne tient pas, suspends la remise.

Remplace les indications du modèle. Conserve exactement le titre, les six libellés, les cinq rubriques dans cet ordre et trois lignes de sources. Aucun tableau, code, gras, balise ou texte à compléter dans le résultat.

```text
# IDENTIFIANT — Nom du projet

- Date de vérification — AAAA-MM-JJ
- Modèle — Non précisé
- Constat — Analyse simple
- Résultat du calcul — Indéterminé
- Signalement associé — Aucun
- Pertinence — Données insuffisantes

## Conclusion
Confiance : Faible, car il manque une pièce déterminante.

## Financement et calcul
Montants, unités, opérations, arrondis et portée des pièces [1].

## Objectifs et résultats
Objectif, échéance, résultat observé ou limite de vérification.

## Pertinence et limites
Écarts par catégorie, explications possibles et vérification à poursuivre.

## Sources
[1] URL directe de la source primaire
[2] Non utilisée
[3] Non utilisée
```

- En deux phrases maximum, justifie la conclusion sous la forme « Confiance : Moyen, car … ». Adapte le niveau aux preuves. Faible si une pièce décisive manque ou en cas de divergence, Moyen si les preuves sont partielles, Élevé si les pièces se recoupent et le calcul se reproduit.
- Indique le modèle réel si connu (60 unités maximum). En contre-expertise, commence le nom du projet par « Contre-expertise ». Choisis un constat autorisé parmi Analyse simple, Aucune anomalie détectée, Signaler une anomalie, Contre-expertise concordante, Expliquée ou écartée. Le signalement vaut # suivi du numéro positif pour une contre-expertise concordante, numéro ou Contrôle automatique pour une explication, Aucun sinon.
- Résultat admis parmi Calcul reproduit, Contesté, Indéterminé. Pertinence parmi Intérêt documenté, Proportionnalité à examiner, Impact à confirmer, Données insuffisantes.
- Renvoie chaque fait ou chiffre à [1], [2] ou [3] dans le corps avec date de consultation, version et repère. Sous Sources, uniquement des URL HTTPS directes (800 caractères maximum, sans espace ni identifiants privés) ou « Non utilisée » pour [2] ou [3]. Cite la fiche officielle du projet CORDIS. Ne prétends pas l’avoir consultée sans l’avoir lue.
- Dans le corps, précise les métadonnées de chaque source utilisée sur sa propre ligne. Exemple fictif à remplacer intégralement — « [1] Nature : rapport public. Version : édition initiale. Consulté le 2025-06-08. »
- Pour CORDIS, commence le financement par huit lignes « Libellé: valeur » dans cet ordre — Convention, Plafond UE, Coût total, Coordinateur, Pays du coordinateur (deux lettres), Début, Fin, Statut. Dates ISO. Seuls SIGNED, CLOSED et TERMINATED sont admis. Une valeur absente vaut « Non disponible ». Signale tout autre statut et suspends la remise. Place les renvois sur la ligne qui suit immédiatement chaque bloc de valeurs.
- Donne ensuite Engagement initial FTS, Variation FTS, Paiements FTS et Part payée, chacun sur une ligne « Libellé: valeur ». Garde le signe de la variation. Euros sans séparateur de milliers. Calcule la part à deux décimales uniquement si le plafond est positif et les paiements connus (100 × paiements / plafond). Donne le total révisé et les millésimes vérifiés.
