# Deployment Guide

The first release is a manual deployment with Docker Compose on a cloud VPS (SRS Appendix D). A CI/CD pipeline comes in a later release.

## 1. Server

| Item | Minimum |
| --- | --- |
| OS | Ubuntu 22.04 or 24.04 (x86_64) |
| CPU and RAM | 2 vCPU and 4 GB RAM. Embeddings run on the Gemini API. So no model runs on the server. |
| Disk | 20 GB. The images take about 1.5 GB. |
| Software | Docker Engine with the Compose plugin. Nginx and Certbot on the host. |
| Firewall | Open ports 22 and 80 and 443 only. |

Point the domain (for example `slt-chat.example.lk`) to the server with an A record.

## 2. First deployment

```bash
# 1. Get the release tag. Tag names follow docs/references/cybergate_best_practices.md.
sudo mkdir -p /opt/slt-sales-chat && sudo chown $USER /opt/slt-sales-chat
git clone <repository URL> /opt/slt-sales-chat
cd /opt/slt-sales-chat
git checkout tags/v1.0.0

# 2. Settings
cp sample.env .env
chmod 600 .env
openssl rand -hex 32          # use the output as JWT_SECRET
openssl rand -hex 24          # use the output as POSTGRES_PASSWORD
nano .env                     # set APP_URL JWT_SECRET POSTGRES_PASSWORD GOOGLE_API_KEY and SMTP_*

# 3. Start
docker compose up -d --build
docker compose ps             # every service is "running". api is "healthy".

# 4. The first admin
docker compose exec api python -m slt_chat_api create-admin admin@example.lk
```

Check these values in `.env` before the first start:

- `APP_URL` is the public HTTPS URL. Password reset links use it.
- `COOKIE_SECURE=true`.
- `EMAIL_PROVIDER=smtp` with working SMTP values. `console` writes reset links into the log.
- `DAILY_COST_LIMIT_USD` is the agreed daily budget.
- `GOOGLE_API_KEY` is the key of a paid Gemini project. The answers and the embeddings both use it.
- `EMBEDDING_MODEL` stays `gemini-embedding-001`. A new model means embedding every document again.

## 3. HTTPS on the host

Only the nginx container has a port on the host: `127.0.0.1:8040`. The host Nginx adds HTTPS in front of it.

`/etc/nginx/sites-available/slt-chat`:

```nginx
server {
    listen 80;
    server_name slt-chat.example.lk;
    location / {
        proxy_pass http://127.0.0.1:8040;
        proxy_http_version 1.1;
        proxy_buffering off;          # the answer stream must not wait in a buffer
        proxy_read_timeout 300s;
        client_max_body_size 25m;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;   # replace, do not append. The login limit uses it.
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/slt-chat /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d slt-chat.example.lk --redirect   # adds HTTPS and sends http:// to https://
```

Certbot renews the certificate by itself. Check it with `sudo certbot renew --dry-run`.

## 4. Check the deployment

- [ ] `curl -s https://slt-chat.example.lk/api/health` returns `{"ok":true}`.
- [ ] `curl -sI http://slt-chat.example.lk` returns a redirect to `https://` (TC-035).
- [ ] Log in as the admin. Create one account for each role and log in with each (TC-002).
- [ ] Upload the SLT price lists on the Knowledge base page.
- [ ] Ask a test question. The answer streams and shows its source.
- [ ] In the browser network tab no response contains an API key (TC-035).
- [ ] `docker compose logs api` shows no question text (NFR-013).

## 5. The website scraper

Run the scraper only after SLT has given written approval (ISD-015). Then start it from the Knowledge base page. Read the report after each run:

- **Short pages** (less than 50 words) often mean that the SLT site layout changed.
- **Failed pages** list the error of each page.
- **Removed pages** returned "404 Not Found". Their text is no longer used.

The proposal is one run a week (SRS Appendix F).

## 6. Backups (NFR-007)

`scripts/backup_db.sh` saves a compressed `pg_dump` in `backups/` and keeps 30 days. Add it to cron:

```bash
crontab -e
0 2 * * * /opt/slt-sales-chat/scripts/backup_db.sh >> /opt/slt-sales-chat/backups/backup.log 2>&1
```

Copy the backups to a second place each week. Restore a backup like this:

```bash
gunzip -c backups/slt_chat_2026-09-04_0200.sql.gz | docker compose exec -T db psql -U slt_chat -d slt_chat
```

The vectors are in the database. So the database backup keeps them too.

## 7. Daily checks

| Check | How |
| --- | --- |
| Containers are up | `docker compose ps` |
| Errors in the API | `docker compose logs --since 24h api | grep -E "ERROR|WARNING"` |
| LLM cost of the day | The Reports page. Also set a monthly spend limit in Google AI Studio (ISD-011). |
| Answers with a thumbs down | The Knowledge base page. Fix the document or the prompt. |
| Disk space | `df -h` and `docker system df` |
| Backup ran | `tail backups/backup.log` |

## 8. Update to a new release

```bash
cd /opt/slt-sales-chat
./scripts/backup_db.sh
git fetch --tags
git checkout tags/v1.0.1
docker compose up -d --build
docker compose ps
```

To roll back check out the previous tag and run `docker compose up -d --build` again. The tables are created at start with `create_all`. It adds new tables but it does not change existing ones. So add a migration tool (for example Alembic) before the first change to an existing table.

## 9. Settings that need a restart

Every setting is read once when the API starts. After you change `.env` run:

```bash
docker compose up -d api
```

`ALLOWED_LINK_DOMAINS` is built into the web app. After you change it run `docker compose up -d --build web`.
