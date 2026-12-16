# Deploying FitTrack to a server

This guide runs the whole stack on one Linux VM with [docker-compose.prod.yml](docker-compose.prod.yml).
Caddy terminates HTTPS with free Let's Encrypt certificates and is the only thing reachable from
the internet.

```
Internet ──443──► caddy ─┬─ fit.example.com ──► frontend (SPA) ──/api──► nginx gateway (rate limits) ──► backend
                         └─ auth.example.com ─► keycloak
             (80 redirects to 443)            postgres, rabbitmq, worker: private network only
```

## 1. What you need

| Item | Minimum |
| --- | --- |
| Linux VM | 4 vCPU, 8 GB RAM, 30 GB disk. The backend and the worker each load PyTorch and the embedding model (about 1 GB each); Keycloak needs about 1 GB. |
| Domain | Two hostnames with DNS A (and AAAA, if you have IPv6) records pointing at the VM, e.g. `fit.example.com` (app) and `auth.example.com` (Keycloak). |
| Firewall | Inbound 22 (SSH), 80 and 443 only. |
| Gemini API key | With a budget or quota limit set. The default model is `gemini-3.5-flash-lite`; override with `FITNESS_GEMINI_MODEL`. |
| Docker | Docker Engine with the Compose v2 plugin. |

## 2. First deploy

```bash
git clone https://github.com/pavansaiambala7/fitness.git /opt/fitness
cd /opt/fitness
cp .env.production.example .env
chmod 600 .env
nano .env            # set the domains, ACME_EMAIL, every password, the Gemini key
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml logs -f caddy keycloak backend
```

Compose refuses to start if a required value in `.env` is missing, so there are no default
passwords in production. Use letters and digits for passwords: they are embedded in connection URLs.

The first start builds the images (the embedding model is downloaded once, at build time, and
baked into the backend image), migrates the database with Alembic, indexes the knowledge base, and
obtains the certificates. Then:

1. Open `https://auth.example.com/admin`, sign in with `KEYCLOAK_ADMIN` / `KEYCLOAK_ADMIN_PASSWORD`.
2. Open `https://fit.example.com`, register an account.
3. Optional: in Keycloak, realm **fitness-oauth2** → Users → *you* → Role mapping → assign `admin`
   (lets you re-index the knowledge base).

## 3. How production differs from `docker-compose.yml`

| Concern | Production setting |
| --- | --- |
| Keycloak | `start` (production mode), `KC_HOSTNAME=https://AUTH_DOMAIN`, `KC_PROXY_HEADERS=xforwarded`, `KC_HTTP_ENABLED=true` (HTTPS ends at Caddy). |
| Realm | `keycloak/realm-fitness.json` reads `FITNESS_APP_URL` for `rootUrl`, `redirectUris` and `webOrigins`; compose sets it to `https://APP_DOMAIN`. |
| Backend | `FITNESS_KEYCLOAK_ISSUER=https://AUTH_DOMAIN/realms/fitness-oauth2` (must equal the token `iss`, or every request is a 401) and `FITNESS_CORS_ORIGINS=["https://APP_DOMAIN"]`. |
| Frontend | `VITE_KEYCLOAK_URL=https://AUTH_DOMAIN` is passed as a build arg, because Vite bakes it into the bundle. |
| Ports | Only Caddy publishes ports (80, 443). Postgres, RabbitMQ, the backend and the gateway are not reachable from outside. |
| Restarts | `restart: unless-stopped` on every service. |
| Memory | A `mem_limit` on every service (backend and worker 1.5 GB, Keycloak 1.5 GB, Postgres 1 GB, RabbitMQ 512 MB). |
| Logs | Docker log rotation (5 × 10 MB per container). |

**Keep the backend to one process.** The outbox relay runs inside the API process; several uvicorn
workers or backend replicas would each run a relay and publish duplicate events. The image starts
uvicorn with `--workers 1`. To handle more coaching load, scale the worker instead.

## 4. Rate limits

The gateway ([backend/nginx.conf](backend/nginx.conf)) limits each client IP:

| Endpoint | Limit | Why |
| --- | --- | --- |
| `POST /api/activities`, `POST /api/recommendations/activity/{id}/regenerate` | 6/min, burst 5 | each one is a Gemini call |
| `PUT /api/users/profile` | 2/min, burst 3 | can regenerate up to 20 recommendations |
| `POST /api/recommendations/rag/query` | 20/min, burst 10 | embedding is CPU-heavy |

Requests over the limit get HTTP 429.

## 5. Backups

[deploy/backup-postgres.sh](deploy/backup-postgres.sh) dumps both `fitness_db` and the `keycloak`
database (users and passwords live there) to `/var/backups/fitness`, keeping 14 days.

```bash
sudo crontab -e
15 2 * * * /opt/fitness/deploy/backup-postgres.sh >> /var/log/fitness-backup.log 2>&1
```

Copy the backup folder off the server as well (rsync, rclone or object storage), and test a restore
once (the command is at the top of the script).

## 6. Monitoring

[deploy/check-health.sh](deploy/check-health.sh) checks the backend `/health`, both public
hostnames, that every container is running, messages in `activity.dlq`, the `activity.queue`
backlog, `FAILED` recommendations in the last hour, outbox events that are not being published, and
disk space. It exits non-zero on a problem and posts to `ALERT_WEBHOOK_URL` if that is set in `.env`.

```bash
*/5 * * * * /opt/fitness/deploy/check-health.sh >> /var/log/fitness-health.log 2>&1
```

An external uptime checker on `https://APP_DOMAIN/` is a good addition, since it still works when
the whole VM is down.

## 7. Updating

```bash
cd /opt/fitness
git pull
docker compose -f docker-compose.prod.yml up -d --build
```

Schema changes are Alembic migrations in `backend/migrations/versions/`; the backend applies them on
startup. After changing a model, create one with:

```bash
cd backend && alembic revision --autogenerate -m "describe the change"   # review the file before committing
```

Dependencies are pinned in `backend/requirements.txt`. To upgrade, edit `backend/requirements.in`,
reinstall in a Python 3.12 virtualenv, and regenerate the lock as described at the top of
`requirements.txt`.

## 8. Notes

- **The realm file is imported only once.** Keycloak skips the import when the realm already exists,
  so later changes to `realm-fitness.json` (or to `APP_DOMAIN`) must be made in the admin console:
  Clients → `fitness-frontend` → Root URL, Valid redirect URIs, Web origins.
- **Admin console exposure.** `https://AUTH_DOMAIN/admin` is public by default. The
  [Caddyfile](deploy/Caddyfile) has a commented block that limits it to your IP address.
- **Email.** Password reset and email verification need SMTP: Keycloak admin console → Realm
  settings → Email, then turn on *Forgot password* under Login. The realm ships with it off.
- **RabbitMQ management UI** is not published. Reach it through an SSH tunnel if you need it:
  `docker compose -f docker-compose.prod.yml exec rabbitmq rabbitmqctl list_queues`, or add a
  temporary `127.0.0.1:15672:15672` port mapping and `ssh -L 15672:localhost:15672 server`.
