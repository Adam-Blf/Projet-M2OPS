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
