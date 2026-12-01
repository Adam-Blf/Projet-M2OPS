"""Contenu des rapports par TD du projet M2Ops (La gazette).

Une entree par TD. Le meme contenu produit le PDF a la charte EFREI et sa version
Markdown lisible sur GitHub (voir build.py) : il n'existe qu'une source.
Etat au 01/12/2026, branche main apres la fusion de toutes les branches.
"""

META_COMMUNE = [
    ("Équipe", "Adam Beloucif, Emilien Morice"),
    ("Module", "Projet M2Ops, La gazette"),
    ("Promotion", "M2 Data Engineering et IA, 2026-2027"),
    ("Dépôt", "github.com/Adam-Blf/Projet-M2OPS"),
    ("État décrit", "branche main au 1er décembre 2026, v1.3.0"),
]

TDS = []


def td(num, slug, titre, date, competences, tagline, content):
    TDS.append({"num": num, "slug": slug, "titre": titre, "date": date,
                "competences": competences, "tagline": tagline, "content": content})


# ---------------------------------------------------------------------- TD 1
td(1, "td01-cadrage", "Cadrage et bornage", "13 novembre 2026", "C7.1",
   "Avant d'écrire une ligne de code, nous avons fixé ce que la gazette lit, ce qu'elle a le "
   "droit d'en garder et l'architecture qui la portera.",
   [
       ("h1", "Ce que le TD demandait"),
       ("p", "La première séance ne fait rien tourner. Elle demande une équipe inscrite avec son "
             "dépôt, une liste de sources vérifiée à la main dans sources.csv (au moins quatre "
             "titres de presse régionale et quatre de presse nationale), une note de cadrage "
             "d'une page et un schéma des six boîtes du pipeline. La note est la première chose "
             "que la grille regarde, au titre de la veille technologique (C7.1)."),
       ("table", ["Attendu", "Où le trouver", "État"],
        [["Équipe et dépôt liés", "plateforme du cours, équipe Adam-Emilien", "fait"],
         ["sources.csv", "190 sources, dont 168 principales et 22 de secours", "fait"],
         ["Note de cadrage", "docs/cadrage.md", "fait"],
         ["Schéma d'architecture", "docs/architecture.md, en Mermaid", "fait"]],
        [1.3, 2.4, 0.6], "Tableau 1. Livrables du TD 1"),
       ("h1", "Comment l'expliquer"),
       ("p", "Le besoin tient en une phrase. Chaque matin à 7 h, une page dit de quoi parle la "
             "presse française, thème par thème, avec trois à cinq titres de sources différentes "
             "et le lien vers l'article d'origine. Nous ne gardons jamais le texte intégral, "
             "seulement le titre, un extrait de 200 caractères au plus, le lien et la date."),
       ("p", "Toutes les sources sont lues par leur flux RSS public. C'est ce que les éditeurs "
             "laissent lire aux machines, c'est stable, et le collecteur s'annonce avec un "
             "User-Agent qui nomme le projet et respecte robots.txt. La liste couvre les 101 "
             "départements et tout l'éventail politique. Ce dernier point a été tranché le 28/11, "
             "après une première version qui écartait l'extrême droite. Un radar éditorial qui "
             "choisit ce dont la presse a le droit de parler n'est plus un radar."),
       ("p", "Côté outils, nous avons retenu Python 3.12, PostgreSQL 16, Docker, des CronJobs k3s "
             "et Terraform. Deux choix du cadrage ont bougé ensuite, sur mesure. TF-IDF et KMeans "
             "ont cédé la place à des embeddings et HDBSCAN au TD 5, et MLflow a été remplacé par "
             "une table runs. Les deux révisions sont écrites dans la note, colonne Révisé."),
       ("h1", "Questions probables du jury"),
       ("callout", "Pourquoi autant de sources ?",
        "La couverture territoriale et l'équilibre politique sont des critères de qualité du "
        "radar. Le volume n'est qu'une conséquence. Le collecteur lit les 168 sources en une "
        "minute environ, la charge reste faible.", "info"),
       ("callout", "Qu'avez-vous écarté ?",
        "SQLite (pas de rôle en lecture seule pour Grafana), MLflow (un service de plus à faire "
        "tourner), KMeans (nombre de thèmes imposé) et Azure en premier choix. La table des "
        "alternatives de la note dit pourquoi pour chacun.", "info"),
       ("h1", "Écarts"),
       ("p", "Aucun. Un titre de section collé à la ligne précédente dans la note a été corrigé à "
             "la fusion du 01/12."),
   ])

# ---------------------------------------------------------------------- TD 2
td(2, "td02-socle", "Le socle : dépôt, conteneurs, première CI", "13 novembre 2026",
   "C7.1, C7.2",
   "Un push sur main produit une image testée et publiée, et une personne extérieure lance "
   "le projet en deux commandes.",
   [
       ("h1", "Ce que le TD demandait"),
       ("p", "Le socle réunit les conteneurs (Dockerfile, docker-compose.yml), deux scripts de "
             "lancement, un premier module qui lit une source et produit du JSON avec son test, "
             "et une CI qui enchaîne lint, tests, build et publication. La séance se termine quand "
             "un push sur main publie une image taguée et qu'une CI rouge bloque la fusion."),
       ("table", ["Attendu", "Où le trouver", "État"],
        [["Conteneurs", "Dockerfile (Python 3.12, utilisateur non root), docker-compose.yml",
          "fait"],
         ["Deux commandes", "bin/dev puis bin/test", "fait"],
         ["Module source vers JSON", "src/export_json.py, tests/test_export_json.py", "fait"],
         ["CI", ".github/workflows/ci.yml, dix étapes", "fait"],
         ["Image taguée", "ghcr.io/adam-blf/projet-m2ops", "fait"],
         ["CI rouge bloque", "protection de main, check build-and-test exigé", "voir écart"],
         ["Documentation", "README.md, CONTRIBUTING.md, docs/ci-cd.md, docs/ci-github.md",
          "fait"]],
        [1.2, 2.6, 0.6], "Tableau 1. Livrables du TD 2"),
       ("h1", "Comment l'expliquer"),
       ("p", "À chaque push, GitHub prête une machine Ubuntu neuve et démarre un PostgreSQL "
             "jetable à côté. Les étapes s'enchaînent et la première qui échoue arrête tout. Une "
             "image n'est jamais publiée si un test casse. Une pull request fait tout le parcours "
             "sauf la publication, puisque son code n'a pas encore été relu."),
       ("table", ["Étape", "Ce qui la fait échouer"],
        [["lint (ruff, flake8)", "une erreur de style ou un import inutile"],
         ["tests (pytest, 107 tests)", "un test rouge, y compris contre la vraie base"],
         ["évaluation du modèle", "une configuration qui dégrade les thèmes (TD 6)"],
         ["gitleaks", "un secret commité, sur tout l'historique (TD 8)"],
         ["build", "une image qui ne se construit pas"],
         ["trivy", "une faille critique ou haute corrigeable dans l'image (TD 8)"],
         ["publication", "jamais depuis une pull request"]],
        [1.6, 2.8], "Tableau 2. Ce que la CI bloque"),
       ("p", "Chaque image porte le sha du commit dans son tag et dans ses labels OCI, si bien "
             "qu'on sait toujours d'où vient ce qui tourne. Sur main, la CI dure entre 1 min 42 s "
             "et 1 min 57 s (trois fusions des 30/11 et 01/12)."),
       ("code", "bin/dev     # base, migrations, première collecte\n"
                "bin/test    # ruff, flake8, pytest", "Démonstration en deux commandes"),
       ("h1", "Écart"),
       ("p", "La protection de main n'est pas appliquée aux administrateurs. La fusion des "
             "branches du 01/12 est passée directement et la CI est devenue verte juste après. "
             "Pour que la règle vaille aussi pour nous, il faut cocher « Do not allow bypassing "
             "the above settings » dans les réglages de la branche."),
   ])

# ---------------------------------------------------------------------- TD 3
td(3, "td03-collecte", "Collecter les flux", "30 novembre 2026", "C7.3",
   "La collecte tourne seule toutes les 30 minutes, ne crée aucun doublon et sait dire, "
   "source par source, ce qui marche.",
   [
       ("h1", "Ce que le TD demandait"),
       ("p", "Il fallait une migration sources, le stockage brut, un début de dictionnaire de "
             "données, un collecteur avec journaux, compteurs et reprise, son orchestration en "
             "code, puis deux tests précis. Le premier fait tomber une source, le second passe "
             "deux fois sur les mêmes flux et vérifie qu'aucun doublon n'apparaît."),
       ("table", ["Attendu", "Où le trouver", "État"],
        [["Schéma versionné", "migrations 001, 002, 007 et 008, appliquées par src/migrate.py",
          "fait"],
         ["Collecteur", "src/collect.py, src/reader.py, src/sources_state.py", "fait"],
         ["Journaux et compteurs", "data/logs, tables collectes et passages", "fait"],
         ["Reprise", "ETag, Last-Modified, réponse brute gardée dans data/raw", "fait"],
         ["Orchestration", "terraform/cronjobs.tf, collecte toutes les 30 min", "fait"],
         ["Test source en panne", "tests/test_collect.py, tests/test_secours.py", "fait"],
         ["Test zéro doublon", "tests/test_db.py, sur vrai PostgreSQL", "fait"],
         ["Dictionnaire", "docs/donnees.md, docs/tables-sources-passages.md", "fait"]],
        [1.3, 2.6, 0.5], "Tableau 1. Livrables du TD 3"),
       ("h1", "Comment l'expliquer"),
       ("p", "Toutes les 30 minutes, le collecteur lit les 168 sources principales en 60 à 95 "
             "secondes. Pour chacune il vérifie robots.txt, demande le flux avec les en-têtes "
             "conditionnels (une réponse 304 ne coûte rien à l'éditeur), sauvegarde la réponse "
             "brute compressée, extrait les articles et les insère avec une clé d'unicité sur "
             "l'URL canonique. Le zéro doublon vient de la base, pas d'une précaution dans le "
             "code, ce qui le rend vrai même si deux passages se chevauchent."),
       ("p", "Une source qui échoue trois fois de suite est mise en sommeil, et sa source de "
             "secours prend le relais. Son état vit dans la table sources. Chaque exécution "
             "laisse en plus une ligne dans passages, avec un statut ok, partiel ou échec, que le "
             "tableau de bord affiche depuis le 01/12."),
       ("code", "SELECT nom, derniere_reussite, echecs_consecutifs, en_sommeil_depuis\n"
                "FROM sources ORDER BY echecs_consecutifs DESC;\n\n"
                "SELECT debut, statut, sources_ok, sources_erreur, articles_ajoutes\n"
                "FROM passages WHERE tache = 'collecte' ORDER BY debut DESC LIMIT 5;",
        "Deux requêtes à montrer"),
       ("callout", "Et si un éditeur coupe son flux ?",
        "Trois échecs, le sommeil, puis la source de secours. Si tout tombe, l'alerte « aucune "
        "collecte réussie depuis 2 h » sonne (TD 8).", "info"),
       ("h1", "Écarts"),
       ("p", "Aucun. La table passages vient de la branche d'Emilien. Elle arrivait avec sa "
             "propre version de la table sources, en doublon de la migration 002. À la fusion du "
             "01/12, nous avons gardé une seule écriture de sources et passé passages en "
             "migration 008, avec ses tests sur la base partagée."),
   ])

# ---------------------------------------------------------------------- TD 4
td(4, "td04-nettoyage", "Nettoyer, contrôler, stocker", "30 novembre 2026", "C7.3",
   "Quatorze règles nommées séparent le bruit des articles, et rien de ce qui est écarté ne "
   "disparaît sans trace.",
   [
       ("h1", "Ce que le TD demandait"),
       ("p", "Ce TD ajoute la normalisation, des règles d'exclusion documentées et testées, les "
             "tables articles_propres et rejets, un rapport de qualité quotidien et des contrôles "
             "qui alertent. Il complète aussi le contrat de données (schéma, fraîcheur, "
             "rétention, ce qu'on ne stocke pas) et commence la traçabilité."),
       ("table", ["Attendu", "Où le trouver", "État"],
        [["Normalisation", "src/normalize.py et ses tests", "fait"],
         ["Règles d'exclusion", "src/rules.py, R01 à R14, tests/test_rules.py", "fait"],
         ["Tables", "migration 003, articles_propres et rejets", "fait"],
         ["Passage de nettoyage", "src/clean.py, à 15 et 45 de chaque heure", "fait"],
         ["Rapport de qualité", "src/report.py, rejets par règle et par source", "fait"],
         ["Contrôles et alerte", "src/controls.py, six contrôles, webhook", "fait"],
         ["Documentation", "docs/qualite.md, docs/donnees.md", "fait"]],
        [1.3, 2.6, 0.5], "Tableau 1. Livrables du TD 4"),
       ("h1", "Comment l'expliquer"),
       ("table", ["Règles", "Ce qu'elles retirent"],
        [["R01 à R03", "titre vide, encodage cassé, titre sans information"],
         ["R04 à R07", "horoscope, jeux et concours, météo du jour, agendas"],
         ["R08", "nécrologies, qui sont des données personnelles"],
         ["R09 et R10", "contenu commercial, rubrique hors actualité"],
         ["R11 et R12", "date dans le futur, article de plus de 48 h"],
         ["R13 et R14", "doublon exact, doublon proche (Jaccard des titres à 0,8 ou plus)"]],
        [1.0, 3.4], "Tableau 2. Les quatorze règles"),
       ("p", "Une règle de filtrage se juge sur ce qu'elle a failli retirer à tort. C'est pour ça "
             "que docs/qualite.md montre, règle par règle, les faux positifs relevés à la main, et "
             "que les tests figent les cas limites. Rien n'est effacé. Un article écarté part "
             "dans rejets avec l'identifiant de sa règle, et d'un titre de l'édition on remonte "
             "jusqu'à la source et à la réponse brute."),
       ("p", "Six contrôles tournent après chaque passage. Ils vérifient qu'aucune date n'est "
             "future, qu'aucun titre n'est vide, qu'aucune source ne dépasse 80 % de rejet, que "
             "le dernier article a moins de 2 h, qu'aucune source ne dort et que les dates "
             "estimées restent sous 20 %. Un contrôle qui passe au rouge alerte une seule fois, "
             "pas à chaque passage. Au premier passage réel, 3 372 articles ont été gardés sur "
             "5 939 entrants."),
       ("callout", "Pourquoi pas Great Expectations ?",
        "C'est une dépendance et un service de plus sur une machine à budget zéro. Six requêtes "
        "SQL lisibles font le même travail et s'affichent telles quelles dans Grafana.", "info"),
       ("h1", "Écarts"),
       ("p", "Aucun. L'alerte qualité a sonné une fois, comme le TD l'exige, lors des essais du "
             "28/11 consignés dans docs/journal.md."),
   ])

# ---------------------------------------------------------------------- TD 5
td(5, "td05-themes", "Regrouper par thèmes (MLOps 1)", "1er décembre 2026, matin",
   "C7.4, syllabus 4.1 et 4.3",
   "Un script reproductible range les articles des dernières 24 h en thèmes, et chaque run "
   "laisse assez de traces pour être rejoué.",
   [
       ("h1", "Ce que le TD demandait"),
       ("p", "Le TD attend un module d'embeddings avec cache, un regroupement et un nommage "
             "paramétrés par fichier, les tables themes et articles_themes, le traçage des runs "
             "et docs/mlops.md. Il faut pouvoir dire quel run a produit les thèmes qui sont en "
             "base."),
       ("table", ["Attendu", "Où le trouver", "État"],
        [["Embeddings avec cache", "src/embeddings.py, table embeddings", "fait"],
         ["Regroupement et nommage", "src/themes.py, src/themes_run.py, config/clustering.yaml",
          "fait"],
         ["Tables", "migration 004, runs, embeddings, themes, articles_themes", "fait"],
         ["Traçage des runs", "table runs (entrée, paramètres, métriques, artefacts)", "fait"],
         ["Documentation", "docs/mlops.md", "fait"]],
        [1.3, 2.6, 0.5], "Tableau 1. Livrables du TD 5"),
       ("h1", "Comment l'expliquer"),
       ("p", "Le titre et l'extrait de chaque article passent dans le modèle "
             "paraphrase-multilingual-MiniLM-L12-v2, en 384 dimensions, sur CPU grâce à "
             "fastembed. Un vecteur calculé n'est jamais recalculé, et le cache fait tomber un "
             "run de 2 min 16 à 11 secondes."),
       ("p", "HDBSCAN regroupe ensuite ces vecteurs en distance cosinus, avec au moins cinq "
             "articles par thème. Il ne fixe pas le nombre de thèmes à l'avance et préfère laisser "
             "un article seul plutôt que de le coller à un sujet qui n'est pas le sien. Chaque "
             "thème reçoit un nom fait de ses mots les plus distinctifs (c-TF-IDF)."),
       ("p", "Le run écrit sa ligne dans runs avec l'empreinte sha256 des articles en entrée, "
             "ses paramètres, ses métriques et ses artefacts, puis chaque thème garde son run_id. "
             "Même entrée et même configuration redonnent les mêmes thèmes."),
       ("kpi", [("0,34", "silhouette HDBSCAN"), ("0,07", "silhouette KMeans"),
                ("11 s", "run avec cache"), ("384", "dimensions")]),
       ("p", "Cette mesure a fait réviser le cadrage. KMeans imposait un nombre de thèmes et "
             "mélangeait les sujets. Quant à MLflow, la table runs donne la même traçabilité sans "
             "serveur à héberger, et Grafana la lit directement."),
       ("h1", "La refonte du 1er décembre"),
       ("p", "La première édition en production a montré la limite. L'encodeur rapproche le "
             "genre d'un article, pas son histoire, et HDBSCAN fabriquait des rubriques. Un thème "
             "« accidents » réunissait un piéton tué à Die et un routier blessé près de Kehl, la "
             "Coupe de France de football côtoyait le XV de France. Nous avons gardé le modèle et "
             "l'algorithme, et ajouté trois règles déterministes dans src/sujets.py."),
       ("table", ["Règle", "Mesure sur les 2 353 articles du 01/12"],
        [["Découpage par noms propres partagés",
          "plus aucun titre de rugby dans la Coupe de France"],
         ["Nom générique = présent dans plus de 4 groupes",
          "Sarkozy n'est plus traité comme générique"],
         ["Rattachement du bruit par nom propre",
          "procès Sarkozy : 71 titres sur 74 regroupés, contre 23"],
         ["Rubrique par vote RSS, sinon centre appris",
          "environ 32 histoires sur 40 bien classées"]],
        [2.2, 2.4], "Tableau 2. Les règles ajoutées et ce qu'elles ont changé"),
       ("p", "Deux essais ont été écartés le même jour, chiffres à l'appui. La méthode leaf de "
             "HDBSCAN laissait 51 titres sur Sarkozy au bruit. L'encodeur mpnet a mis 70 minutes "
             "à vectoriser les articles, contre 6 pour MiniLM, pour le même nombre d'histoires. "
             "Pas de LLM non plus, puisque le TD 5 demande un seul modèle et un seul algorithme."),
       ("code", "python -m src.themes_run\n\n"
                "SELECT run_id, debut, n_articles, hash_entree,\n"
                "       metriques->>'silhouette' AS silhouette\n"
                "FROM runs WHERE etape = 'themes' ORDER BY debut DESC LIMIT 3;",
        "Lancer un run et le retrouver"),
       ("h1", "Écarts"),
       ("p", "Aucun."),
   ])

# ---------------------------------------------------------------------- TD 6
td(6, "td06-evaluation", "Évaluer, versionner, déployer le modèle (MLOps 2)",
   "1er décembre 2026, après-midi", "C7.4, syllabus 2.4 et 4.2 à 4.6",
   "Un changement de paramètres est évalué par la CI, promu s'il tient ses seuils, et un "
   "retour arrière tient en une commande.",
   [
       ("h1", "Ce que le TD demandait"),
       ("p", "Il faut une évaluation automatique avec seuils, un échantillon relu et enregistré, "
             "une règle de dérive vérifiée à chaque run, un registre de versions que le pipeline "
             "lit, une promotion par la CI, un retour arrière exécuté et une fiche modèle."),
       ("table", ["Attendu", "Où le trouver", "État"],
        [["Évaluation à seuils", "src/evaluation.py, config/evaluation.yaml", "fait"],
         ["Relecture enregistrée", "python -m src.registry relecture, table relectures", "fait"],
         ["Règle de dérive", "config/evaluation.yaml, section derive", "fait"],
         ["Registre", "src/registry.py, migration 005", "fait"],
         ["Lecture de la version en service", "src/matin.py lit le registre", "fait"],
         ["Promotion par la CI", "étape src.eval_ci sur les vecteurs d'hier", "fait"],
         ["Retour arrière", "python -m src.registry retour-arriere", "fait"],
         ["Fiche modèle", "docs/fiche-modele.md, docs/mlops.md", "fait"]],
        [1.4, 2.5, 0.5], "Tableau 1. Livrables du TD 6"),
       ("h1", "Comment l'expliquer"),
       ("table", ["Mesure", "Seuil", "Pourquoi"],
        [["silhouette", "0,20 au moins", "en dessous, les thèmes ne sont plus séparés"],
         ["part de bruit", "80 % au plus", "au-delà, presque rien n'est regroupé"],
         ["nombre de thèmes", "10 au moins", "une journée de presse a au moins dix sujets"],
         ["plus gros thème", "15 % au plus", "pas de thème géant qui avale tout"]],
        [1.2, 1.0, 2.2], "Tableau 2. Les seuils de config/evaluation.yaml"),
       ("p", "Chaque run reçoit un verdict ok, revue ou recale. La dérive se déclare quand la "
             "silhouette passe sous 0,25 deux runs de suite, ou quand le nombre de thèmes s'écarte "
             "de plus de 50 % de la moyenne des sept derniers runs. La relecture humaine tire dix "
             "articles et demande qu'au moins sept soient bien placés. C'est la seule mesure qui "
             "juge le sens des thèmes, et aucun outil ne la fera à notre place."),
       ("p", "Une pull request qui touche config/clustering.yaml passe par la CI, qui regroupe un "
             "instantané des vecteurs d'hier (sans texte d'article) et compare aux seuils. Si "
             "c'est rouge, rien ne fusionne. Si c'est vert, l'image part et le run du matin évalue "
             "en conditions réelles. Un candidat recalé ne remplace jamais la version en service, "
             "car src/matin.py lit toujours la production dans le registre et jamais le dernier "
             "run venu."),
       ("callout", "Ce qu'un incident nous a appris",
        "Le 28/11, un test avait promu des paramètres factices et le regroupement suivant a "
        "échoué. L'édition est quand même parue sur le dernier bon run. Depuis, le registre "
        "refuse un jeu de paramètres incomplet, avec un test fusionné le 01/12.", "warn"),
       ("code", "python -m src.registry statut\n"
                "python -m src.registry retour-arriere\n"
                "python -m src.eval_ci tests/fixtures/eval/vecteurs-hier.npz",
        "Version en service, retour arrière, barrière de la CI"),
       ("p", "Le 01/12, la barrière de la CI donne une silhouette de 0,3317 et un plus gros "
             "thème à 1,5 % des articles. Le retour arrière a été joué de la v7 à la v6 puis "
             "de nouveau à la v7, sur de vrais articles."),
       ("p", "La refonte du 01/12 sert de démonstration grandeur nature. La nouvelle "
             "configuration entre dans le registre comme candidate au prochain run, est évaluée "
             "contre les seuils, puis promue sans geste manuel si elle les tient."),
       ("h1", "Ce qui reste"),
       ("p", "La relecture humaine n'a pas encore été faite sur un vrai run. C'est elle qui "
             "aurait vu les rubriques de faits divers, quand les seuils donnaient un verdict "
             "ok avec une silhouette de 0,35. Elle est à faire sur le premier run de la v1.3.0."),
   ])

# ---------------------------------------------------------------------- TD 7
td(7, "td07-edition", "Livrer la gazette : l'édition de 7 h", "18 janvier 2027 (livré en avance)",
   "C7.3, C7.4, C8.2",
   "L'édition se construit, se contrôle et se publie seule. Il reste à l'allumer sur la "
   "machine de production.",
   [
       ("h1", "Ce que le TD demandait"),
       ("p", "Le TD 7 attend le générateur d'édition, son archive et une URL stable, des "
             "contrôles en sortie testés, l'enchaînement planifié à 7 h, le déploiement décrit en "
             "code, le journal de bord, le délai entre un commit et l'édition qui l'embarque, puis "
             "l'inventaire et le coût de l'infrastructure."),
       ("table", ["Attendu", "Où le trouver", "État"],
        [["Générateur et gabarit", "src/edition.py, src/publish.py, config/edition.yaml", "fait"],
         ["Archive et URL stable", "index.html, edition.json, archives.html", "fait"],
         ["Contrôles en sortie", "edition.check, tests/test_edition.py, table editions", "fait"],
         ["Enchaînement planifié", "src/matin.py, CronJob à 6 h 50", "fait"],
         ["Déploiement en code", "terraform/edition.tf, cronjobs.tf, postgres.tf",
          "décrit, pas appliqué"],
         ["Journal et exploitation", "docs/journal.md, docs/exploitation.md", "fait"],
         ["Délai commit vers édition", "docs/ci-cd.md", "à mesurer"],
         ["Inventaire et coût", "docs/infra.md", "fait"]],
        [1.4, 2.4, 0.7], "Tableau 1. Livrables du TD 7"),
       ("h1", "Comment l'expliquer"),
       ("p", "À 6 h 50, src/matin.py regroupe les articles nettoyés dans la nuit avec la version "
             "du modèle en service, choisit trois à cinq titres de sources différentes par thème "
             "et passe l'édition aux contrôles. Elle est refusée s'il n'y a aucun thème valide, si "
             "un thème est trop maigre, si un article a passé la limite de fraîcheur, si un lien "
             "apparaît deux fois, si la couverture est insuffisante ou si la génération finit "
             "après l'heure limite."),
       ("p", "Une édition refusée ne paraît pas. Celle d'hier reste à l'URL stable, la table "
             "editions garde le motif, et l'alerte de 7 h 30 sonne. L'édition est servie par "
             "nginx non root, en lecture seule."),
       ("p", "La production tourne en k3s sur la machine d'Emilien, pour un coût nul, avec "
             "l'accord du jury noté le 28/11. Azure reste chiffré en réserve dans docs/infra.md. "
             "Le premier enchaînement complet, joué le 28/11 sur la base de démonstration, a "
             "donné 30 thèmes et 2 770 articles couverts, avec un regroupement en 12 secondes."),
       ("code", "python -m src.matin --hors-horaire", "Jouer l'enchaînement hors de 7 h"),
       ("h1", "La mise en service du 1er décembre"),
       ("p", "Emilien a déployé la v1.2.1. Deux pannes sont apparues et ont été corrigées le jour "
             "même, chacune par une PR avec son test. La base, créée par la V1, gardait une "
             "ancienne table sources (migration 009). Les fichiers de l'édition étaient écrits "
             "en 600 et nginx ne pouvait pas les lire (v1.3.0)."),
       ("p", "La première édition de production a été publiée à 12 h 06 avec 2 343 articles, "
             "et 165 sources lues sans erreur sur 168. Le commit du correctif datait de 11 h 47, "
             "soit 19 minutes entre un commit et une édition qui l'embarque, tâches lancées à la "
             "main. En marche normale, ce délai est borné par l'édition du lendemain à 6 h 50."),
       ("p", "Depuis la v1.3.0, l'édition suit le modèle d'une revue de presse. Chaque sujet "
             "est une seule histoire, rangée dans une rubrique, avec pour titre l'article le "
             "plus représentatif, un résumé de deux extraits attribués et le nombre de médias "
             "qui en parlent. Les faits divers locaux passent dans « En bref »."),
       ("h1", "Ce qui reste"),
       ("p", "Vérifier l'édition automatique de 6 h 50 le 02/12, la première au nouveau format, "
             "et la noter dans le journal de bord."),
   ])

# ---------------------------------------------------------------------- TD 8
td(8, "td08-supervision", "Surveiller et administrer", "18 janvier 2027 (livré en avance)", "C8.1",
   "Un tableau de bord versionné, trois alertes qui ont déjà sonné et une sauvegarde "
   "restaurée pour de vrai.",
   [
       ("h1", "Ce que le TD demandait"),
       ("p", "Il faut exposer les métriques de la gazette, de la machine et du modèle, "
             "provisionner le tableau de bord en code, écrire deux alertes avec destinataire "
             "et le runbook qui va avec, restaurer une sauvegarde, simuler une panne, "
             "justifier les limites de ressources et écrire les SLO."),
       ("table", ["Attendu", "Où le trouver", "État"],
        [["Tableau de bord en code", "scripts/gen_dashboard.py, terraform/grafana/la-gazette.json",
          "fait, 32 panneaux"],
         ["Alertes", "terraform/grafana/alerting.yaml, trois règles", "fait"],
         ["Runbook", "docs/runbook.md, une fiche par alerte", "fait"],
         ["Sauvegarde", "scripts/sauvegarde.sh, CronJob à 7 h 20, 14 gardées", "fait"],
         ["Restauration consignée", "docs/journal.md, 28/11", "fait sur base de test"],
         ["Panne simulée", "docs/journal.md, 28/11", "fait en local"],
         ["Limites justifiées", "docs/infra.md", "fait"],
         ["SLO, sécurité, conformité", "panneaux SLO, docs/securite.md", "fait"]],
        [1.4, 2.4, 0.7], "Tableau 1. Livrables du TD 8"),
       ("h1", "Comment l'expliquer"),
       ("p", "Le tableau de bord se lit de haut en bas. La première ligne parle de la gazette "
             "(édition du jour, heure de parution, SLO de publication avant 7 h 30 et de "
             "fraîcheur). Viennent ensuite les sources, avec depuis le 01/12 l'historique des "
             "passages de collecte et de purge, puis la machine et enfin le modèle sur 30 jours. "
             "Il se modifie dans git et jamais dans l'interface, sinon il dériverait sans que "
             "personne le voie."),
       ("p", "Les trois alertes couvrent l'édition absente à 7 h 30, la collecte en panne depuis "
             "2 h et le modèle recalé deux jours de suite. Chacune pointe vers sa fiche du "
             "runbook. Pour les prouver, nous avons branché Grafana sur une base vide. Les deux "
             "premières sont passées en alerte, le message est arrivé sur le webhook, puis la base "
             "rebranchée les a levées 1 min 45 plus tard."),
       ("p", "La sauvegarde a été restaurée de bout en bout. Sur 336 lignes de la table "
             "collectes, nous avons supprimé la table, restauré le dump et retrouvé 336 lignes."),
       ("callout", "Pourquoi des fichiers .prom ?",
        "Les étapes sont des jobs courts qui n'existent plus quand Prometheus passe. Le "
        "collecteur textfile garde leur dernière valeur entre deux exécutions.", "info"),
       ("h1", "Ce qui reste"),
       ("p", "La panne simulée et la restauration ont été faites en local. Il faudra les "
             "rejouer en production. Depuis le 01/12, le point de contact Discord n'est "
             "provisionné que si ALERT_WEBHOOK_URL est renseigné, car sans URL Grafana refusait "
             "de démarrer. Tant que le webhook manque, les alertes se lisent dans Grafana. "
             "La sauvegarde, seul job sans limite mémoire, en a maintenant une de 256 Mio."),
   ])

# ---------------------------------------------------------------------- TD 9
td(9, "td09-iac", "L'infrastructure en code", "10 février 2027 (livré en grande partie)", "C8.2",
   "Tout est décrit en Terraform depuis le TD 3. Ce qui manque se mesure sur la machine de "
   "production.",
   [
       ("h1", "Ce que le TD demandait"),
       ("p", "Le TD 9 veut toute l'infrastructure en code avec son README, les secrets hors du "
             "dépôt, une commande de déploiement, une reconstruction de zéro chronométrée, "
             "l'inventaire et le coût, le chiffrement en transit et au repos, une optimisation "
             "chiffrée et une revue planifiée de la dérive."),
       ("table", ["Attendu", "Où le trouver", "État"],
        [["Infrastructure en code", "terraform/ (base, CronJobs, édition, Grafana, Prometheus)",
          "fait"],
         ["Secrets hors du dépôt", ".env ignoré, .env.example, Secrets Kubernetes, gitleaks",
          "fait"],
         ["Commande de déploiement", "bin/tf, docs/deploiement.md", "fait"],
         ["Reconstruction chronométrée", "docs/deploiement.md", "à faire"],
         ["Inventaire et coût", "docs/infra.md", "fait"],
         ["Chiffrement", "docs/securite.md", "transit chiffré, disque non chiffré"],
         ["Optimisation chiffrée", "docs/infra.md", "fait"],
         ["Revue de dérive", "docs/infra.md, docs/exploitation.md", "planifiée chaque lundi"]],
        [1.4, 2.4, 0.8], "Tableau 1. Livrables du TD 9"),
       ("h1", "Comment l'expliquer"),
       ("p", "Rien n'est cliqué. La base, les CronJobs, l'édition, Grafana, Prometheus, les rôles "
             "et les volumes sont décrits dans terraform/, et bin/tf transforme les variables du "
             "fichier .env en variables Terraform. Les mots de passe vivent dans des Secrets "
             "Kubernetes, référencés et jamais inscrits dans la description d'un pod. L'état "
             "Terraform, qui contient ces mots de passe en clair, reste chez Emilien en droits "
             "600 et hors de git."),
       ("p", "La dérive se vérifie avec terraform plan. Un écart signale qu'une ressource a été "
             "touchée à la main. Les 212 URL de flux sont en HTTPS, vérifiées une à une. "
             "L'édition, elle, est servie en HTTP sur le réseau interne, ce qui demandera une "
             "terminaison TLS avant toute exposition publique."),
       ("code", "bin/tf init -upgrade\n"
                "bin/tf plan -out=plan.tfplan     # relire, rien ne doit être détruit sans raison\n"
                "bin/tf apply plan.tfplan", "Déployer ou reconstruire"),
       ("p", "Le relevé du 01/12 tranche le chiffrement au repos. Le disque de servemilien est en "
             "ext4 sans LUKS et n'est pas chiffré. Les articles sont publics, mais l'état "
             "Terraform "
             "et le .env contiennent des secrets, et nous l'écrivons comme un risque."),
       ("p", "Les services permanents utilisent 199 Mio sur 1 536 Mio de limites, soit 13 %. "
             "Prometheus en prend 30 sur 512. Nous proposons de le passer à 256 Mio, ce qui rend "
             "3,3 % de la mémoire d'une machine partagée, à confirmer après une semaine."),
       ("h1", "Ce qui reste"),
       ("p", "La reconstruction de zéro chronométrée, idéalement par une autre équipe. Emilien "
             "doit aussi lancer bin/tf apply une fois pour le cache du modèle et la limite de la "
             "sauvegarde."),
   ])

# ---------------------------------------------------------------------- TD 10
td(10, "td10-rapport", "Consolider et remettre le rapport", "10 février 2027 (rapport écrit)",
   "C7.1 à C8.2",
   "Le rapport technique existe en version 1.0.0. Il faudra le remettre à jour après la mise "
   "en service.",
   [
       ("h1", "Ce que le TD demandait"),
       ("p", "Le dernier TD demande le rapport technique avec sa table des critères en annexe, "
             "et un dépôt propre où chaque preuve citée s'ouvre. Un lecteur qui l'ouvre dans six "
             "mois doit pouvoir reconstruire la gazette et comprendre ses choix."),
       ("table", ["Attendu", "Où le trouver", "État"],
        [["Rapport technique", "docs/rapport.md, rendu en docs/rapport.pdf par scripts/rapport.py",
          "fait"],
         ["Table des 17 critères", "annexe A du rapport", "fait"],
         ["Dépôt propre", "toutes les branches fusionnées dans main le 01/12", "fait"],
         ["Rapports par TD", "docs/rapports/", "fait le 01/12"]],
        [1.3, 2.7, 0.5], "Tableau 1. Livrables du TD 10"),
       ("h1", "Comment l'expliquer"),
       ("p", "Le rapport suit la grille. Chaque section renvoie à un fichier du dépôt, à un run de "
             "la CI ou à un chiffre mesuré, et l'annexe A dit pour chacun des 17 critères où lire "
             "la preuve. C'est la première page à ouvrir avec le dépôt à côté. Ces rapports par TD "
             "en sont le complément oral, séance par séance."),
       ("h1", "Ce qui reste"),
       ("p", "Le rapport sera repris après la mise en service, pour y mettre la première édition "
             "de 7 h, le délai commit vers édition et la reconstruction chronométrée. Le nombre de "
             "tests y a été mis à jour le 01/12, à 107."),
   ])
