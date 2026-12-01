# Rapports par TD

Un rapport par séance, pour expliquer l'existant à l'oral ou à un nouveau membre : ce que
le TD demandait, ce qui est livré et où, comment ça marche, comment le montrer, les
questions probables et ce qui reste ouvert. État au 01/12/2026, `main` après la fusion de
toutes les branches.

Chaque rapport existe en PDF à la charte EFREI et en Markdown, générés depuis une seule
source, `pdf/contenu.py` :

```bash
pip install -r requirements-docs.txt
python docs/rapports/pdf/build.py
```

| TD | Sujet | Statut | Rapport |
|---|---|---|---|
| 1 | Cadrage et bornage | livré | [md](td01-cadrage.md), [pdf](td01-cadrage.pdf) |
| 2 | Socle : dépôt, conteneurs, première CI | livré | [md](td02-socle.md), [pdf](td02-socle.pdf) |
| 3 | Collecter les flux | livré | [md](td03-collecte.md), [pdf](td03-collecte.pdf) |
| 4 | Nettoyer, contrôler, stocker | livré | [md](td04-nettoyage.md), [pdf](td04-nettoyage.pdf) |
| 5 | Regrouper par thèmes (MLOps 1) | livré | [md](td05-themes.md), [pdf](td05-themes.pdf) |
| 6 | Évaluer, versionner, déployer le modèle (MLOps 2) | livré | [md](td06-evaluation.md), [pdf](td06-evaluation.pdf) |
| 7 | Livrer la gazette : l'édition de 7 h | livré en local, mise en service à faire | [md](td07-edition.md), [pdf](td07-edition.pdf) |
| 8 | Surveiller et administrer | livré, panne simulée en prod à faire | [md](td08-supervision.md), [pdf](td08-supervision.pdf) |
| 9 | L'infrastructure en code | décrit en code, chronométrage à faire | [md](td09-iac.md), [pdf](td09-iac.pdf) |
| 10 | Consolider et remettre le rapport | rapport écrit (v1.0.0) | [md](td10-rapport.md), [pdf](td10-rapport.pdf) |

Les TD 7 à 10 ont lieu les 18 janvier et 10 février : leurs livrables sont en avance, ce
qui reste dépend surtout de la mise en service sur `servemilien`.

## Ce qui reste ouvert, tous TD confondus

| Point | TD | Qui | Bloqué par |
|---|---|---|---|
| `bin/tf apply` sur `servemilien`, puis noter la première édition de 7 h dans `docs/journal.md` | 7 | Emilien | rien |
| Mesurer le délai commit vers édition (`docs/ci-cd.md`) | 7 | Emilien | la mise en service |
| Panne simulée en production, détectée par alerte et résolue par le runbook | 8 | binôme | la mise en service |
| Reconstruction de zéro chronométrée (`docs/deploiement.md`) | 9 | Emilien | la mise en service |
| Chiffrement au repos (LUKS ou non) et TLS devant l'édition (`docs/securite.md`) | 9 | Emilien | rien |
| Trouver un troisième membre (la plateforme exige 3) | tous | binôme | rien |
