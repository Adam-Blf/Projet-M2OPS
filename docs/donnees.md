# Données : contrat et dictionnaire

Ce document dit ce que La gazette stocke, sous quelle forme, combien de temps, et ce
qu'elle ne stocke jamais. Il est complété à chaque TD qui ajoute une table.

## Ce qu'on ne stocke pas

- Le texte intégral d'un article, les images, les commentaires.
- Aucune donnée personnelle de lecteur ou de lectrice : pas de profil, pas de suivi, pas de compte.
- Les auteurs des articles (`dc:creator`) ne sont pas repris.

## Les sources (`sources.csv`, table `sources`)

`sources.csv` est la liste de référence, versionnée dans git. Le collecteur la recopie
à chaque passage dans la table `sources` (migration `002_sources.sql`), qui ajoute l'état
de chaque source.

### Couverture

190 sources vérifiées une à une le 2026-11-28 (HTTP 200, flux lisible, `robots.txt` qui
autorise notre User-Agent) :

| | Nombre |
|---|---|
| Sources principales | 168 |
| dont nationales (PQN) | 48, de l'extrême gauche à l'extrême droite, plus le service public |
| dont régionales (PQR) | 120 : quotidiens, indépendants, France 3 (13 régions), ici (44 stations), outre-mer |
| Sources de secours | 22 : actu.fr par région (13), Le Parisien par département (9) |
| Départements couverts par au moins une source principale | 101 sur 101, plus la Polynésie et la Nouvelle-Calédonie |

La colonne `orientation` est **indicative** : elle reprend le positionnement couramment
admis de chaque titre et sert uniquement à vérifier que l'éventail politique est couvert.
Elle n'entre dans aucun calcul.

Le script qui a vérifié chaque flux est `scripts/verifier_sources.py` : il se relance sur
le fichier entier et dit, pour chaque source, le code HTTP, l'accord de `robots.txt` et le
nombre d'items.

### Sources de secours, deux niveaux

1. **Même titre, autre flux** (`acces_secours`) : si le flux principal répond en erreur ou
   ne répond pas, le collecteur essaie aussitôt l'URL de secours du même titre (par exemple
   `une.xml` puis `en_continu.xml` pour Le Monde). L'appel est journalisé `secours_url`, et
   la ligne du journal porte `via_secours`.
2. **Autre titre, même département** (`role = secours`) : ces sources ne sont pas collectées
   en temps normal. Dès qu'une source principale est endormie, les sources de secours qui
   couvrent un de ses départements entrent dans la collecte, jusqu'à ce qu'elle soit
   réveillée.

### Sources écartées, et pourquoi

| Source | Raison |
|---|---|
| Ouest-France | `robots.txt` interdit le flux à notre User-Agent |
| Le Point | `robots.txt` interdit le flux |
| Bastamag, Imaz Press | `robots.txt` interdit le flux |
| Marianne, Les Échos, La Nouvelle République, Franc-Tireur | HTTP 403 au User-Agent du projet |
| Groupe Centre France (La Montagne, Le Berry, L'Yonne...), La Provence, Corse-Matin, La Marseillaise, France-Antilles | aucun flux RSS public trouvé |
| Var-Matin, Courrier picard, la 1ère (sauf Nouvelle-Calédonie) | flux qui répond mais vide |

Leurs départements restent couverts par d'autres titres (France 3, ici, quotidiens voisins).

### Table `sources`

| Colonne | Type | Sens |
|---|---|---|
| `source_id` | texte, clé | identifiant stable dérivé du nom (`le-monde`) |
| `nom`, `type`, `region`, `url_flux` | texte | recopiés de `sources.csv` |
| `actif` | booléen | `false` = source endormie, le collecteur ne l'appelle plus |
| `derniere_reussite` | horodatage | dernier passage en 200 ou 304 |
| `echecs_consecutifs` | entier | remis à zéro à chaque réussite |
| `derniere_erreur` | texte | message du dernier échec |
| `en_sommeil_depuis` | horodatage | date de mise en sommeil |
| `etag`, `last_modified` | texte | en-têtes conditionnels du dernier 200 |

**Mise en sommeil** : au 3e échec consécutif (`SLEEP_AFTER`), la source passe `actif = false`
et l'événement `source_endormie` (niveau `warning`) part dans les journaux ; le bilan du run
(`data/logs/runs.jsonl`) liste les sources endormies. Réveil à la main, après vérification :
`python -m src.sources_state --reveiller "Le Monde"`.

## Les articles bruts (table `articles_bruts`)

Un item par ligne, tel que reçu, sans doublon : l'URL canonique est unique, la base refuse
le second exemplaire (`ON CONFLICT DO NOTHING`). La réponse HTTP brute est en plus gardée
telle quelle, avant tout parsing, dans `data/raw/AAAA-MM-JJ/<source>/HHMMSS.xml.gz`.

| Colonne | Type | Sens |
|---|---|---|
| `id` | entier | clé technique |
| `url_canonique` | texte, unique | lien sans paramètres de suivi ; clé de dédoublonnage |
| `lien` | texte | lien tel que publié |
| `titre` | texte | titre nettoyé des balises |
| `extrait` | texte, 200 car. max | résumé court, jamais le texte intégral |
| `publie_le` | horodatage UTC | date de publication annoncée (peut manquer) |
| `rubrique` | texte | catégorie annoncée par le flux |
| `titre_presse` | texte | titre du flux |
| `source_id`, `source`, `type`, `region` | texte | provenance |
| `collecte_le` | horodatage | moment de l'insertion |
| `run_id` | texte | passage de collecte qui l'a inséré : on retrouve son journal |

**Écart assumé avec la feuille de route** : elle propose des fichiers JSON sous
`articles_bruts/`. Nous gardons le brut deux fois : la réponse HTTP exacte en fichier
compressé (preuve de ce qui a été reçu, rejouable) et l'item en table (unicité tenue par la
base, requêtes de contrôle directes). Un fichier JSON par item ajouterait des dizaines de
milliers de petits fichiers par semaine sans rien apporter de plus.

## Les articles propres (table `articles_propres`, TD 4)

Un article gardé par le nettoyage, normalisé. `brut_id` (unique) pointe vers l'article brut :
d'un article propre on remonte à sa source, à son passage de collecte (`run_id`) et au fichier
brut du jour. Colonnes en plus du brut : `titre_cle` (titre sans accents ni ponctuation, pour
le dédoublonnage), `date_estimee` (vrai si la date de publication manquait), `nettoye_le`.
Contraintes tenues par la base : titre non vide, extrait de 200 caractères au plus, URL unique.

## Les rejets (table `rejets`, TD 4)

Un article écarté, avec sa règle (`R01_titre_vide`...), et pour un doublon l'identifiant de
l'article propre dont il est la copie (`doublon_de`). Chaque article brut est dans exactement
une des deux tables.

## Schéma versionné

Le schéma vit dans `migrations/NNN_nom.sql`, appliqué dans l'ordre et une seule fois
(`schema_migrations`), sous un verrou PostgreSQL pour que deux tâches lancées ensemble ne
se marchent pas dessus. `python -m src.migrate --status` dit ce qui est appliqué.

## Fraîcheur et rétention

| Donnée | Durée | Où |
|---|---|---|
| Articles bruts (table) | 7 jours (`RETENTION_DAYS`) | purge quotidienne à 7 h 30 |
| Réponses brutes `data/raw/` | 7 jours | même purge |
| Journaux `data/logs/*.jsonl` | 7 jours | même purge |
| Articles propres et rejets | 7 jours, avec leur brut (`ON DELETE CASCADE`) | même purge |
| Rapports de qualité `data/rapports/` | 90 jours (`REPORT_RETENTION_DAYS`) | même purge |
| Éditions (TD 7) | à définir au TD 7 : un mois chaud, puis stockage froid | |

Collecte toutes les 30 minutes : un article est en base moins de 30 minutes après sa
parution dans le flux de son titre.
