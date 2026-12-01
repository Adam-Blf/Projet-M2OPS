"""Genere le tableau de bord Grafana « La gazette, supervision » (TD 8).

Le tableau de bord est du code : on modifie ce script, on relance, on commite le JSON.
Jamais d'edition dans l'interface (allowUiUpdates: false).

    python scripts/gen_dashboard.py      # ecrit terraform/grafana/la-gazette.json
"""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "terraform" / "grafana" / "la-gazette.json"
PG = {"type": "grafana-postgresql-datasource", "uid": "m2ops-pg"}
PROM = {"type": "prometheus", "uid": "m2ops-prom"}
TODAY = "(now() AT TIME ZONE 'Europe/Paris')::date"

_id = 0


def _next():
    global _id
    _id += 1
    return _id


def row(title, y):
    return {"type": "row", "title": title, "id": _next(), "collapsed": False,
            "gridPos": {"h": 1, "w": 24, "x": 0, "y": y}, "panels": []}


def sql(ref, query, fmt="table"):
    return {"refId": ref, "datasource": PG, "rawQuery": True, "editorMode": "code",
            "format": fmt, "rawSql": query}


def prom(ref, expr, legend=""):
    return {"refId": ref, "datasource": PROM, "expr": expr, "legendFormat": legend}


def panel(kind, title, targets, x, y, w, h, unit=None, desc="", thresholds=None, **extra):
    p = {"type": kind, "title": title, "id": _next(), "description": desc,
         "gridPos": {"h": h, "w": w, "x": x, "y": y}, "targets": targets,
         "datasource": targets[0]["datasource"],
         "fieldConfig": {"defaults": {}, "overrides": []}, "options": {}}
    if unit:
        p["fieldConfig"]["defaults"]["unit"] = unit
    if thresholds:
        p["fieldConfig"]["defaults"]["thresholds"] = {
            "mode": "absolute",
            "steps": [{"color": c, "value": v} for v, c in thresholds]}
        p["fieldConfig"]["defaults"]["color"] = {"mode": "thresholds"}
    p.update(extra)
    return p


ROUGE_VERT = [(None, "red"), (1, "green")]


def build():
    panels = []
    y = 0
    panels.append(row("La gazette aujourd'hui", y))
    y += 1
    panels += [
        panel("stat", "Édition publiée aujourd'hui", [sql("A", f"""
SELECT CASE WHEN EXISTS (SELECT 1 FROM editions WHERE jour = {TODAY} AND statut = 'publiee')
THEN 1 ELSE 0 END AS publiee""")], 0, y, 4, 4, thresholds=ROUGE_VERT,
              desc="1 = publiée, 0 = pas (encore) publiée ou refusée"),
        panel("stat", "Heure de publication", [sql("A", f"""
SELECT to_char(publie_le AT TIME ZONE 'Europe/Paris', 'HH24:MI') AS heure
FROM editions WHERE jour = {TODAY}""")], 4, y, 4, 4),
        panel("stat", "Articles couverts (24 h)", [sql("A", f"""
SELECT n_articles FROM editions WHERE jour = {TODAY}""")], 8, y, 4, 4),
        panel("stat", "Thèmes de l'édition", [sql("A", f"""
SELECT n_themes FROM editions WHERE jour = {TODAY}""")], 12, y, 4, 4),
        panel("stat", "SLO : publiée avant 7 h 30 (30 jours)", [sql("A", """
SELECT round(100.0 * count(*) FILTER (WHERE statut = 'publiee' AND
  (publie_le AT TIME ZONE 'Europe/Paris')::time < '07:30') / greatest(count(*), 1), 1) AS slo
FROM editions WHERE jour > (now() AT TIME ZONE 'Europe/Paris')::date - 30""")],
              16, y, 4, 4, unit="percent", thresholds=[(None, "red"), (95, "green")],
              desc="Objectif : au moins 95 % des jours"),
        panel("stat", "SLO : articles de moins de 24 h", [sql("A", """
SELECT count(*) AS hors_slo FROM articles_propres p
JOIN articles_themes a ON a.propre_id = p.id JOIN themes t ON t.id = a.theme_id
JOIN editions e ON e.run_themes = t.run_id
WHERE e.jour = (now() AT TIME ZONE 'Europe/Paris')::date
  AND p.publie_le < e.genere_le - interval '24 hours'""")],
              20, y, 4, 4, thresholds=[(None, "green"), (1, "red")],
              desc="Articles de plus de 24 h dans les thèmes de l'édition du jour : objectif 0"),
    ]
    y += 4
    panels.append(row("Les étapes", y))
    y += 1
    panels += [
        panel("timeseries", "Durée des étapes du matin (s)", [prom(
            "A", "gazette_etape_duree_secondes", "{{etape}}")], 0, y, 8, 7, unit="s"),
        panel("timeseries", "Durée de la collecte (s)", [sql("A", """
SELECT date_trunc('minute', min(quand)) AS time, sum(duree_ms) / 1000.0 AS "secondes cumulées"
FROM collectes WHERE $__timeFilter(quand) GROUP BY run_id ORDER BY 1""", "time_series")],
              8, y, 8, 7, unit="s"),
        panel("stat", "Contrôles de qualité au vert", [prom(
            "A", "sum(gazette_qualite_controle_ok) / count(gazette_qualite_controle_ok) * 100")],
              16, y, 8, 7, unit="percent", thresholds=[(None, "red"), (100, "green")]),
    ]
    y += 7
    panels.append(row("Les sources", y))
    y += 1
    panels += [
        panel("table", "Sources sur 24 h", [sql("A", """
SELECT c.source_id AS source, count(*) AS passages,
  round(100.0 * count(*) FILTER (WHERE c.statut IN ('ok', 'not_modified')) / count(*)) AS "ok %",
  sum(coalesce(c.inseres, 0)) AS "articles nouveaux",
  max(c.quand) FILTER (WHERE c.statut IN ('ok', 'not_modified')) AS "dernière réussite",
  bool_or(c.via_secours) AS secours
FROM collectes c WHERE c.quand > now() - interval '24 hours'
GROUP BY c.source_id ORDER BY "ok %", source""")], 0, y, 14, 10),
        panel("table", "Rejets par règle et par source (24 h)", [sql("A", """
SELECT regle, source_id AS source, count(*) AS rejets FROM rejets
WHERE rejete_le > now() - interval '24 hours' GROUP BY regle, source_id ORDER BY 3 DESC
LIMIT 30""")], 14, y, 10, 10),
    ]
    y += 10
    panels += [
        panel("table", "Passages de collecte et de purge (7 jours)", [sql("A", """
SELECT debut AS "début", tache AS "tâche", statut, sources_ok AS "sources ok",
  sources_erreur AS "sources en erreur", articles_ajoutes AS "ajoutés",
  articles_supprimes AS "supprimés", duree_s AS "durée (s)", erreur
FROM passages WHERE debut > now() - interval '7 days' ORDER BY debut DESC""")],
              0, y, 24, 8, desc="Une ligne par exécution (table passages). Une ligne "
              "restée en_cours signale un processus tué en route."),
    ]
    y += 8
    panels.append(row("La machine", y))
    y += 1
    panels += [
        panel("timeseries", "CPU utilisé (%)", [prom(
            "A", '100 * (1 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m])))', "cpu")],
              0, y, 6, 6, unit="percent"),
        panel("timeseries", "Mémoire utilisée (%)", [prom(
            "A", "100 * (1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)",
            "mémoire")], 6, y, 6, 6, unit="percent"),
        panel("gauge", "Disque utilisé (%)", [prom(
            "A", '100 * (1 - node_filesystem_avail_bytes{mountpoint="/"} / '
                 'node_filesystem_size_bytes{mountpoint="/"})')], 12, y, 4, 6, unit="percent",
              thresholds=[(None, "green"), (80, "orange"), (90, "red")]),
        panel("stat", "Taille de la base", [sql("A", "SELECT pg_database_size(current_database())"
                                                     " AS taille")], 16, y, 4, 6, unit="bytes"),
        panel("stat", "Coût consommé", [sql("A", "SELECT 0 AS euros")], 20, y, 4, 6,
              unit="currencyEUR", desc="Machine d'Emilien, accord du jury : aucun coût "
                                       "d'hébergement (docs/infra.md)"),
    ]
    y += 6
    panels.append(row("Le modèle, 30 derniers jours", y))
    y += 1
    model_ts = """
SELECT debut AS time, (metriques->>'{m}')::float AS "{label}" FROM runs
WHERE etape = 'themes' AND statut <> 'echec' AND debut > now() - interval '30 days' ORDER BY 1"""
    panels += [
        panel("timeseries", "Silhouette", [sql("A", model_ts.format(m="silhouette",
                                                                    label="silhouette"),
                                               "time_series")], 0, y, 6, 7),
        panel("timeseries", "Part de bruit", [sql("A", model_ts.format(m="part_bruit",
                                                                       label="bruit"),
                                                  "time_series")], 6, y, 6, 7,
              unit="percentunit"),
        panel("timeseries", "Nombre de thèmes", [sql("A", model_ts.format(m="n_themes",
                                                                          label="thèmes"),
                                                     "time_series")], 12, y, 6, 7),
        panel("stat", "Version en service", [sql("A", """
SELECT version FROM versions_modele WHERE statut = 'production'""")], 18, y, 6, 3),
        panel("table", "Derniers verdicts", [sql("A", """
SELECT debut AS quand, version_modele AS version, verdict, motifs FROM runs
WHERE etape = 'themes' ORDER BY debut DESC LIMIT 10""")], 18, y + 3, 6, 4),
    ]
    y += 7
    panels.append(row("Sécurité et conformité", y))
    y += 1
    panels += [
        panel("stat", "Bruts au-delà de la rétention (7 j)", [sql("A", """
SELECT count(*) FROM articles_bruts WHERE collecte_le < now() - interval '8 days'""")],
              0, y, 6, 4, thresholds=[(None, "green"), (1, "red")],
              desc="Objectif 0 : la purge de 7 h 30 tourne (un jour de marge)"),
        panel("stat", "Extraits plus longs que 200 caractères", [sql("A", """
SELECT count(*) FROM articles_bruts WHERE char_length(extrait) > 200""")],
              6, y, 6, 4, thresholds=[(None, "green"), (1, "red")]),
        panel("stat", "Sources endormies",
              [sql("A", "SELECT count(*) FROM sources WHERE NOT actif")],
              12, y, 6, 4, thresholds=[(None, "green"), (1, "orange")]),
        panel("text", "Secrets et images", [sql("A", "SELECT 1")], 18, y, 6, 4,
              options={"mode": "markdown", "content":
                       "**Secrets détectés : 0** et **CVE critiques : 0** sont tenus par la CI "
                       "(gitleaks et trivy bloquants) : une PR qui en contient ne fusionne pas. "
                       "Historique : onglet Actions du dépôt."}),
    ]
    return {"title": "La gazette, supervision", "uid": "la-gazette", "editable": False,
            "schemaVersion": 39, "tags": ["m2ops"], "timezone": "Europe/Paris",
            "time": {"from": "now-7d", "to": "now"}, "refresh": "5m", "panels": panels}


if __name__ == "__main__":
    OUT.write_text(json.dumps(build(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"ecrit {OUT}")
