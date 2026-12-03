#!/usr/bin/env bash
# Daily database backup (NFR-007). Keeps 30 days (ISD data rules).
# Run it from cron on the server, for example at 2.00 AM:
#   0 2 * * * /opt/slt-sales-chat/scripts/backup_db.sh >> /opt/slt-sales-chat/backups/backup.log 2>&1
set -euo pipefail

cd "$(dirname "$0")/.."
set -a; . ./.env; set +a

mkdir -p backups
file="backups/slt_chat_$(date +%Y-%m-%d_%H%M).sql.gz"
docker compose exec -T db pg_dump -U "${POSTGRES_USER:-slt_chat}" -d "${POSTGRES_DB:-slt_chat}" | gzip > "$file"
chmod 600 "$file"
find backups -name 'slt_chat_*.sql.gz' -mtime +30 -delete
echo "$(date '+%F %T') backup saved: $file ($(du -h "$file" | cut -f1))"
