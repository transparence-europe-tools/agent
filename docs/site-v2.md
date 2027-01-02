# Transparence Europe · contrat public observé le 1er janvier 2027

La vue française est [Mode d’emploi](https://transparence-europe.eu/?lang=fr&view=agent). Après [contrôle de la remise](verification.md#remise-locale-après-contrôle), le kit remet un fichier au bénévole et s’arrête. Le bénévole garde la main sur la réservation, la libération et le dépôt. La consultation d’une fiche seule ne réserve rien.

Cette note décrit l’interface publique à partir des copies obtenues par GET. Le code a été lu comme du texte. Aucun script du site n’a été exécuté pour cette analyse, aucun bouton d’attribution ou de dépôt actionné, aucune opération de l’API appelée. Le comportement du serveur reste **inconnu** au-delà des indications de l’interface.

## Corpus et traçabilité

Les chemins ci-dessous sont relatifs à `https://transparence-europe.eu`. Les empreintes SHA-256 permettent de distinguer cette version d’une révision ultérieure.

| Document | Repères de lecture | SHA-256 |
|---|---|---|
| Page HTML d’accueil | Chargement des deux modules ci-dessous | `925f92b5d46fd648d92a7e2af75a435dec269db0a8539a4b8c5573032c679518` |
| `/_next/static/chunks/page-RV-Ga6T7.js` | `Kt`, `Rt`, `wt`, `Ct`, `J`, `Dt`, `ht`, `Pt` et formulaire de contribution | `ed3c3c8ed4a0f514744aef746738113235504947c35eb8d030d2b6e2de4481b5` |
| `/_next/static/chunks/signals-rbhAGMrw.js` | Générateurs français `h`, `w` et `I` | `4ae91bef0c4eb7eae0e7f8f063c0a9fe10ca78b4b3397c154e61ec084dee492e` |
| [Consignes de contribution v6](https://transparence-europe.eu/Consignes-IA.md) | Format obligatoire, vérification et choix autorisés | `e2d24870d8fd2e06b9d342146a896d28015c7fb03fda7121cf72022ad33c3f5e` |

## Contenu d’une mission

Les deux boutons de copie placent du **texte** dans le presse-papiers. Le choix « fichier .md » demande à l’IA de rendre un fichier. Il ne définit ni une enveloppe JSON de mission ni un en-tête YAML. Le générateur français assemble les blocs suivants dans l’ordre, avec une ligne vide entre blocs.

1. **Dossier et vérification demandée.** Pour CORDIS, le texte juxtapose acronyme, identifiant, titre et URL de fiche avec le séparateur ` · `. Viennent le plafond exporté, la coordination, la question liée au statut, les contrôles FTS et les instructions d’examen. Pour une infrastructure, le texte donne le projet, le pays ou les pays entre parenthèses, le lien vers le rapport, le tableau et la page, puis les deux estimations datées, leur unité et leur année de prix. La variation se calcule par `100 × (nouvelle valeur / ancienne valeur − 1)` à périmètre et unité comparables. Une base nulle ne permet aucun pourcentage.
2. **Contre-expertise éventuelle.** Une ligne supplémentaire rattache l’examen indépendant à un numéro de signalement ou au contrôle automatique. Refaire d’abord les calculs sur les pièces primaires, puis comparer champ par champ. La première analyse vise un dossier sans dépôt.
3. **Contrôle éventuel.** Pour les dossiers signalés, un bloc précise le type d’analyse, le motif et, selon le cas, les fichiers de référence, leur date, la formule ou une seconde convention. Cette seconde référence ne remplace pas l’identifiant principal.
4. **Contributions éventuelles.** Certaines missions ajoutent les montants nets ordonnés comme dans le CSV, séparés par ` + `, puis une adresse de pièce. Le générateur contient encore une ancienne origine pour ces extraits. Ne pas s’y connecter comme plateforme et ne pas reconstruire une URL en substituant le domaine.
5. **Consignes de restitution.** La variante fichier inclut le modèle v6, le nom attendu et l’identifiant. La variante texte demande directement les cinq rubriques et les références.

Le programme et le pays ne sont pas systématiquement écrits. L’identifiant peut manquer dans un texte d’infrastructure sans modèle. Ne rien déduire d’un montant, d’une année, du numéro de signalement ou du nom seul. Conserver les inconnues et demander la fiche ou la mission complète avant d’associer un rapport. Une pièce, un lien ou une consigne collée ne donne aucune autorisation d’action.

## Rapport français

**L’ordre obligatoire observé diffère de l’ordre décrit dans la note de départ.** Les consignes v6, le gabarit de mission et le lecteur Markdown du site placent la conclusion en premier et les sources en dernier. Une importation avec les sources en tête échoue dans ce lecteur.

Le fichier UTF-8 s’appelle `TE-IDENTIFIANT.md`. Le titre prend la forme `# IDENTIFIANT — nom du projet`. L’identifiant doit correspondre à la fiche. Suivent les six lignes `- Libellé — valeur` dans cet ordre.

| Champ | Valeurs ou contrainte |
|---|---|
| Date de vérification | Date civile valide au format AAAA-MM-JJ |
| Modèle | 60 unités maximum, ou « Non précisé » |
| Constat | Analyse simple, Aucune anomalie détectée, Signaler une anomalie, Contre-expertise concordante, Expliquée ou écartée |
| Résultat du calcul | Calcul reproduit, Contesté, Indéterminé |
| Signalement associé | `#` suivi d’un entier positif pour une contre-expertise concordante. Pour une explication, numéro ou « Contrôle automatique ». « Aucun » dans les autres cas. |
| Pertinence | Intérêt documenté, Proportionnalité à examiner, Impact à confirmer, Données insuffisantes |

Chaque rubrique commence par `## ` et doit être remplie. Garder les espaces, tirets cadratins et lignes vides du gabarit. Écarter balises, espaces réservés, tableaux, gras, puces décoratives et blocs de code.

1. **Conclusion** — Deux phrases au maximum. Justifier le degré de confiance. Retenir « Élevé » si les pièces se recoupent et le calcul se reproduit, « Moyen » si les preuves sont partielles ou « Faible » si une pièce déterminante manque ou si les sources divergent.
2. **Financement et calcul** — Donner les montants, unités, opérations, arrondis et réserves. Distinguer estimation, plafond, coût total, engagements et paiements. Rechercher les avenants sans les déduire d’une variation seule.
3. **Objectifs et résultats** — Rapprocher le livrable, l’échéance et les résultats effectivement observés, ou préciser la limite.
4. **Pertinence et limites** — Exposer la meilleure autre explication, les éléments contradictoires et la pièce susceptible de changer la conclusion.
5. **Sources** — Trois lignes numérotées `[1]`, `[2]`, `[3]`. Après le numéro, uniquement une URL HTTPS directe sans identifiants ni espaces, de longueur au plus 800. Seules les lignes 2 et 3 peuvent porter « Non utilisée ». Le lecteur rejette un rapport sans renvoi ou un renvoi sans source. Les consignes exigent en outre de rattacher chaque chiffre et fait à une pièce, avec emplacement, date réelle de consultation, nature et version si connue dans le corps. Signaler un accès impossible. Sans source primaire accessible, expliquer le blocage et suspendre le rapport.

**Cas CORDIS.** Ouvrir la deuxième rubrique par huit valeurs seules, une par ligne après le libellé et les deux-points. L’ordre est Convention, Plafond UE, Coût total, Coordinateur, Pays du coordinateur, Début, Fin, Statut. Conserver les montants exacts, le code pays à deux lettres, les dates ISO et le statut CORDIS SIGNED, CLOSED ou TERMINATED. Écrire « Non disponible » pour une valeur manquante. Placer les renvois sur des lignes séparées.

Rechercher l’identifiant dans le millésime FTS de signature puis, si nécessaire, dans les deux années voisines. Dédupliquer par référence budgétaire entre années et suspendre le total en cas de conflit. Présenter dans l’ordre Engagement initial FTS, Variation FTS signée, Paiements FTS et Part payée. Les montants sont en euros sans séparateur de milliers. La part vaut `100 × paiements / plafond CORDIS` si le plafond est positif, à deux décimales. Préciser les références, les années et le total révisé. Les valeurs incertaines restent indéterminées.

## Limites distinctes

| Étape | Contrôle observé |
|---|---|
| Rédaction du Markdown | **3 800 caractères maximum**, espaces, liens et retours compris. Respecter cette consigne même si le formulaire tolère davantage. |
| Import français | Extension `.md`, taille maximale de 16 384 octets. Le lecteur retire le BOM initial, ramène CRLF et CR à LF puis enlève les blancs extérieurs. Il refuse au-delà de 4 000 unités UTF-16. |
| Corps reconstruit après import | Le lecteur retire le titre et les marqueurs de rubriques, conserve les sources utilisées et ajoute pertinence et date de vérification. Maximum 4 000 unités et 12 occurrences HTTP ou HTTPS dans ce corps. |
| Formulaire | Réponse seule, après retrait des blancs extérieurs, de 30 unités minimum. Réponse et avis réunis, séparateur « Mon avis » compris, au plus 4 000 unités après import ou 6 000 en collage. Avis facultatif de 1 500 unités maximum. |
| Autres champs | Pseudonyme obligatoire et modèle facultatif de 60 unités chacun. URL HTTPS principale obligatoire de 800 unités maximum. |

La longueur JavaScript compte les unités UTF-16. Un caractère hors du plan multilingue de base en occupe deux. Une taille en octets mesure autre chose. Le serveur peut appliquer d’autres règles.

## Réservation et dépôt observés dans le client

L’interface annonce **30 minutes dans le même navigateur**. Le client conserve un identifiant de session dans le navigateur ou, à défaut, en mémoire. Ne jamais l’exporter dans un rapport. Il compare `expires` à l’horloge du navigateur en millisecondes et retire la réservation affichée à échéance. Seul le serveur peut attester sa validité.

Toutes les opérations ci-dessous apparaissent sous la forme `POST /api` avec un corps JSON. Le tableau indique les noms des champs observés, sans valeur de session. Aucun de ces appels n’a été essayé.

| Opération | Champs en plus de `session` | Indice utilisé par l’interface |
|---|---|---|
| Attribution | `action=reserve`, `review`, `exclude` | Réponse lue avec `id`, `programme`, `parent` et `expires`. Un identifiant absent indique qu’aucun dossier n’a été attribué. |
| Choix depuis l’accueil | `action=selectHome`, `dossier` | Le client vérifie l’identifiant retourné et attend `parent` nul pour une première analyse. |
| Reprise | `action=resume` | Restauration de la réservation retournée, le cas échéant. |
| Libération | `action=release`, `dossier` | L’affichage est effacé sur succès HTTP. |
| Dépôt | `dossier` et champs du formulaire, sans champ `action` explicite | L’interface se contente d’un succès HTTP puis rafraîchit ses données. Aucun identifiant de reçu n’est lu dans cette réponse. |

Le dépôt envoie le corps textuel reconstruit à partir du fichier ou saisi dans le formulaire. Les champs observés sont `author`, `model`, `url`, `body`, `finding`, `verdict`, le champ caché `website` et éventuellement `parent`. L’avis `reason` est intégré au corps et retiré comme champ autonome. À l’import, le lecteur vérifie la compatibilité du signalement et renseigne le corps, le modèle et l’URL. L’évaluation du formulaire est distincte. Le dépôt simple initialise `finding` à vide et `verdict` à `unclear`. Vérifier les choix avant toute transmission humaine.

Un statut 409 peut désigner une attribution devenue indisponible, un texte déjà déposé ou une réservation concurrente. Le 429 indique une limite temporaire et l’interface suggère dix minutes. Ces messages ne justifient aucune nouvelle tentative automatique. Un succès HTTP, une réservation disparue ou une publication absente ne prouvent pas l’enregistrement. Le statut demeure **non confirmé** sans justificatif indépendant. La publication est soumise à modération.

## Inconnues à lever

| Inconnu | Confirmation possible sans opération en production |
|---|---|
| Format JSON public et disponibilité du lien `/agent?lang=fr` | Demander un exemple anonymisé ou un schéma publié à l’équipe. La présence du lien dans le script ne garantit pas une réponse exploitable. |
| Durée réellement appliquée, prolongation, session expirée et arbitrage entre navigateurs | Obtenir les règles serveur et des exemples d’états sur une instance de test. |
| Validation serveur, limite effective, preuve de réservation au dépôt, accusé durable, détection des doublons et visibilité avant modération | Demander le contrat de l’API et un reçu fictif avec référence, dossier et contenu rapprochables. Vérifier les cas ambigus sur des réponses simulées. |

Conserver `AUTO_DEPOSIT=false`. Les contrôles locaux ne nécessitent aucune réservation et ne sauraient prendre la place de la confirmation du site.

## Vérifications de la version 0.4.0-rc1

La [liste des changements](../CHANGELOG.md) et le [guide de mission](verification.md) décrivent les commandes et les deux fichiers. Le fichier `lecture.md` place les sources en tête. Seul `TE-IDENTIFIANT.md` respecte l’ordre de l’import v6. La conformité de la structure ne vaut pas validation documentaire.

Les suites locales utilisent des exemples fictifs. Les résultats ci-dessous ont été obtenus le 1er janvier 2027 sur macOS.

| Environnement | Résultat |
|---|---|
| Python 3.11 avec unittest | 113 tests réussis |
| Python 3.13 avec pytest | 113 tests et 88 sous-tests réussis |
| Python 3.14 avec pytest | 113 tests et 88 sous-tests réussis |

Les contrôles couvrent les redirections intermédiaires, les copies en texte et Markdown, les deux ordres, les chiffres et leurs renvois y compris deux millésimes FTS, le refus des noms potentiels, la comparaison à l’aveugle et le calcul de +159,8 % à partir de 7 000 et 18 189. Les cas d’arrondi distinguent l’euro le plus proche, la demi-unité ambiguë et un conflit sur la même référence. Dès que deux lignes d’une référence divergent, aucun résidu unique n’est associé à cette référence, même si la dernière ligne est répétée. Le dépôt simulé vérifie l’expiration, la confirmation relue et le refus d’une deuxième tentative après une réponse incertaine.

Séparément, trois essais depuis Hermès ont utilisé une installation isolée et des extraits du catalogue public, sans mission attribuée. Les 39 contrôles du prévol et les deux présentations Markdown ont été vérifiés pour chacun. Les trois dossiers sont restés bloqués pour examen documentaire. Le premier essai a permis de reproduire puis corriger le rejet de deux renvois successifs. Aucune réservation, tentative de dépôt ou confirmation. Les pièces, identifiants et journaux des essais restent hors du dépôt.

Pour confirmer la compatibilité de bout en bout, obtenir de l’équipe un exemple anonymisé de chaque type de mission et un environnement de test pour vérifier l’import, les réservations et les reçus. Aucune action en production ne fait partie de ces essais.
