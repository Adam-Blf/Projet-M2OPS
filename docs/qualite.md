# Qualité des données

## Dix pollueurs relevés dans les vraies données (TD 3)

Relevés le 2026-11-28 sur une collecte réelle des 168 sources principales (3 520 articles).
Chacun deviendra une règle d'exclusion au TD 4.

| # | Pollueur | Exemple réel | Source |
|---|---|---|---|
| 1 | Horoscope | « L'horoscope du samedi 28 novembre 2026 : un week-end placé sous le signe des retrouvailles » | Sud Radio |
| 2 | Jeu-concours | « Quiz 100% Gironde ! Jouez et gagnez votre séjour au Futuroscope » | ici Gironde |
| 3 | Météo du jour | « Météo pour ce mardi 24 novembre 2026 en Corse » | Alta Frequenza |
| 4 | Agenda d'offres d'emploi | « Emploi : l'agenda du 30 novembre au 7 décembre » | La Voix du Nord |
| 5 | Agenda culturel | « Agenda culturel... des jours qui viennent » | Madinin-Art |
| 6 | Nécrologie (nom d'une personne privée décédée : donnée personnelle) | « Nécrologie. Céramiste de talent décédé... » | Le Journal de Saône-et-Loire |
| 7 | Dépêche reprise à l'identique | « États-Unis. L'armée de l'air visée par une cyberattaque ? ... » publié par 8 titres du même groupe | Le Dauphiné, Le Progrès, L'Est Républicain... |
| 8 | Titre sans information | « 1 jour - 1 mot » | Madinin-Art |
| 9 | Article ancien resté dans le flux | 909 items publiés il y a plus de 7 jours | plusieurs flux |
| 10 | Rubrique hors actualité | rubrique « TéléObs » (programme et critiques télé), 27 items | L'Obs |

Plus 115 items sans date de publication : à dater par leur heure de collecte, pas à jeter.

## Ce que la recherche a déjà appris

Une première recherche par mots-clés naïve a montré à quel point une règle peut être trop
gourmande : « astro » attrape « gastronomie », « publi » attrape « dette publique »,
« concours » attrape « Miss France » et « Le Meilleur Pâtissier », « emploi » attrape un
article de LCP sur les territoires zéro chômeur. Les règles du TD 4 seront donc ancrées :
mot entier, début de titre, ou rubrique, et chacune aura ses contre-exemples dans les tests.

Faux positifs à ne pas exclure : « REPLAY » et « EN DIRECT » (de vrais articles, souvent
sportifs ou politiques), « EuroMillions : le gagnant... » (un fait divers, pas un tirage).

## Les règles d'exclusion (TD 4)

Implémentées dans `src/rules.py`, testées dans `tests/test_rules.py` avec, pour chacune, un
exemple réel écarté et les faux positifs réels qui doivent rester. Appliquées dans l'ordre :
la première qui correspond donne son identifiant au rejet.

| Id | Ce qu'elle écarte | Pourquoi | Exemple réel |
|---|---|---|---|
| R01_titre_vide | titre vide après nettoyage | rien à afficher | (aucun vu, garde-fou) |
| R02_encodage | titre encore cassé après réparation (`Ã©`, caractère de remplacement) | illisible | `Ã‰lections` irréparable |
| R03_titre_court | titre de moins de 15 caractères | pas d'information | « 1 jour - 1 mot », « EMISSION 11 » |
| R04_horoscope | « horoscope », « astrologie » (mot entier) | hors actualité | Sud Radio, horoscope du jour |
| R05_jeux | quiz en tête de titre, jeu-concours, « jouez et gagnez », résultats de tirage, mots fléchés | hors actualité, souvent commercial | « Quiz 100% Gironde ! Jouez et gagnez... » |
| R06_meteo | bulletin météo **daté** (jour de semaine ou date) | répétitif, sans thème | « Météo pour ce mardi 24 novembre 2026 en Corse » |
| R07_agenda | agenda en tête de titre, agenda emploi, sorties du week-end | listes, pas des articles | « Emploi : l'agenda du 30 novembre au 7 décembre » |
| R08_necrologie | nécrologie, avis de décès | donnée personnelle d'une personne privée | « Nécrologie. Céramiste de talent décédé... » |
| R09_publi | contenu partenaire ou sponsorisé, publireportage, code promo, bons plans | publicité | « Les bons plans pour sortir ce week-end » |
| R10_rubrique | rubriques hors actualité : TéléObs, programme TV, horoscope, bons plans, nécrologie | catégorie entière hors sujet | rubrique « TéléObs » de L'Obs |
| R11_date_future | date de publication à plus d'une heure dans le futur | date fausse, fausserait la fraîcheur | (garde-fou) |
| R12_perime | publié il y a plus de 48 h | l'édition parle des dernières 24 h | ancien article resté dans un flux hebdomadaire |
| R13_doublon_exact | même titre normalisé, ou même URL, qu'un article gardé des 48 dernières heures | dépêche reprise par plusieurs titres | une dépêche reprise par 8 titres du groupe EBRA |
| R14_doublon_proche | titres d'au moins 5 mots, Jaccard sur les mots ≥ 0,8 | même dépêche « à deux mots près » | variante avec un mot ajouté |

Le premier publié est gardé, et le rejet d'un doublon garde l'identifiant de l'article gardé
(`rejets.doublon_de`) : on sait toujours de quoi il était la copie.

**Normalisation** (`src/normalize.py`, une fonction pure par transformation, un test chacune) :
balises HTML retirées, entités décodées (deux passes), mojibake réparé (`Ã©` vers `é`),
espaces et ponctuation typographique ramenés à leur forme simple, dates en UTC, extrait coupé à
200 caractères sur une fin de mot. Un article sans date prend son heure de collecte et est
marqué `date_estimee`.

## Ajustements, et pourquoi

| Date | Règle | Ce qui a changé | Ce qui l'a montré |
|---|---|---|---|
| 2026-11-28 | R06_meteo | limitée aux bulletins datés | « Météo : froid intense, jusqu'à -8 °C attendus » est une actualité |
| 2026-11-28 | R10_rubrique | « Jeux » retiré de la liste | chez La Dépêche et Midi Libre, la rubrique « Jeux » publie de vrais articles (loterie belge) |
| 2026-11-28 | contrôle de taux de rejet | ne compte que les règles de contenu | au premier passage, R12_perime rejette 40 % (historique des flux) et mettait 17 sources au rouge, dont des hebdomadaires sains |

## Les contrôles de qualité

`src/controls.py`, lancé à la fin de chaque passage du nettoyage. Ce ne sont pas des tests de
code : ce sont des faits vérifiés sur la base réelle.

| Contrôle | Fait vérifié |
|---|---|
| aucune_date_future | aucun article propre daté à plus d'une heure dans le futur |
| aucun_titre_vide | aucun article propre sans titre |
| taux_rejet_source_max_80 | aucune source (au moins 10 articles dans la journée) avec plus de 80 % de rejets **de contenu** |
| fraicheur_moins_de_2h | le dernier article propre a moins de 2 h : le pipeline vit |
| aucune_source_endormie | aucune source en sommeil |
| dates_estimees_max_20 | au plus 20 % des articles du jour sans date de publication |

**Assertions maison plutôt qu'un outil dédié.** Great Expectations et Soda savent faire ces
contrôles, mais au prix d'une dépendance lourde, d'un format de configuration à apprendre, et
d'un service de plus à faire tourner sur une machine à budget zéro. Six requêtes SQL lisibles
suffisent, et le TD 8 n'a qu'un fichier de métriques à collecter.

**Métriques** : `data/metrics/qualite.prom`, format texte Prometheus
(`gazette_qualite_controle_ok`, `gazette_qualite_controle_valeur`), à collecter au TD 8.

**Alerte** : quand un contrôle passe au rouge, un message part vers `ALERT_WEBHOOK_URL`
(webhook Discord ou Slack, rangé dans le Secret Kubernetes `m2ops-alert`). Une seule fois par
passage au rouge : l'état précédent est gardé dans `data/state/controles.json`. Le
2026-11-28, l'alerte a sonné pour de vrai sur la collecte complète (17 sources au-dessus de
80 %, voir l'ajustement ci-dessus), journalisée faute de canal configuré à ce moment.

## Le rapport de qualité

Regénéré à chaque passage, archivé par jour : `data/rapports/qualite-AAAA-MM-JJ.md` et `.json`
(entrés, gardés, rejetés, rejets par règle et par source, les cinq rejets les plus fréquents
avec un exemple). Conservé 90 jours.

Premier rapport réel, 2026-11-28 : 5 939 articles entrés, 3 372 gardés, 2 567 rejetés, dont
2 363 périmés (historique des flux au premier passage), 108 doublons exacts et 26 proches.
