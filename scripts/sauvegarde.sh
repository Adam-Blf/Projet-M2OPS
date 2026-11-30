#!/bin/sh
# Sauvegarde de la base (TD 8), lancee par le CronJob backup (image postgres).
# pg_dump compresse vers /backups, puis garde les BACKUP_GARDE derniers fichiers.
# Restauration : docs/runbook.md, « Restaurer la base ».
set -eu

dir="${BACKUP_DIR:-/backups}"
garde="${BACKUP_GARDE:-14}"
horodate="$(date -u +%Y%m%dT%H%M%SZ)"
fichier="$dir/m2ops-$horodate.sql.gz"

mkdir -p "$dir"
# --clean --if-exists : le dump sait se restaurer sur une base deja peuplee.
pg_dump --clean --if-exists | gzip -c > "$fichier.tmp"
mv "$fichier.tmp" "$fichier"
octets=$(wc -c < "$fichier")
echo "{\"event\": \"sauvegarde\", \"fichier\": \"$fichier\", \"octets\": $octets}"

# Rotation : ne garder que les plus recentes.
ls -1t "$dir"/m2ops-*.sql.gz 2>/dev/null | tail -n +"$((garde + 1))" | while read -r vieux; do
    rm -f "$vieux"
    echo "{\"event\": \"sauvegarde_purge\", \"fichier\": \"$vieux\"}"
done
