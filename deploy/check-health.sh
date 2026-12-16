#!/usr/bin/env bash
# Health and backlog checks. Run from cron every few minutes, for example:
#
#   */5 * * * * /opt/fitness/deploy/check-health.sh >> /var/log/fitness-health.log 2>&1
#
# Exits non-zero and prints ALERT lines when something is wrong. If ALERT_WEBHOOK_URL is set
# in .env, each alert is also POSTed there as JSON {"text": "..."} (Slack, Discord via
# /slack, ntfy, etc.).
set -uo pipefail

APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
COMPOSE=(docker compose -f "$APP_DIR/docker-compose.prod.yml" --project-directory "$APP_DIR")
set -a
# shellcheck source=/dev/null
source "$APP_DIR/.env"
set +a

DLQ_MAX="${DLQ_MAX:-0}"                       # alert when activity.dlq holds more messages than this
QUEUE_MAX="${QUEUE_MAX:-50}"                  # alert when activity.queue backs up past this
FAILED_WINDOW="${FAILED_WINDOW:-1 hour}"      # look-back window for FAILED recommendations
FAILED_MAX="${FAILED_MAX:-0}"
OUTBOX_STUCK_MINUTES="${OUTBOX_STUCK_MINUTES:-5}"

alerts=()
alert() { alerts+=("$1"); echo "$(date -Is) ALERT $1"; }

# 1. Backend health (through the gateway) and the two public hostnames (through Caddy).
"${COMPOSE[@]}" exec -T nginx wget -qO- http://127.0.0.1:8080/health >/dev/null 2>&1 \
    || alert "backend /health is failing"
curl -fsS --max-time 10 "https://${APP_DOMAIN}/" -o /dev/null \
    || alert "web app at https://${APP_DOMAIN} is not answering"
curl -fsS --max-time 10 "https://${AUTH_DOMAIN}/realms/fitness-oauth2/.well-known/openid-configuration" -o /dev/null \
    || alert "Keycloak realm endpoint at https://${AUTH_DOMAIN} is failing"

# 2. Containers that are not running.
for svc in caddy postgres rabbitmq keycloak backend worker nginx frontend; do
    state="$("${COMPOSE[@]}" ps --format '{{.State}}' "$svc" 2>/dev/null | head -1)"
    [[ "$state" == "running" ]] || alert "container $svc is ${state:-missing}"
done

# 3. RabbitMQ: dead letters and backlog.
queues="$("${COMPOSE[@]}" exec -T rabbitmq rabbitmqctl -q list_queues name messages 2>/dev/null)"
dlq="$(awk '$1=="activity.dlq"{print $2}' <<<"$queues")"
backlog="$(awk '$1=="activity.queue"{print $2}' <<<"$queues")"
[[ -n "$dlq" && "$dlq" -gt "$DLQ_MAX" ]] && alert "activity.dlq holds $dlq dead-lettered message(s)"
[[ -n "$backlog" && "$backlog" -gt "$QUEUE_MAX" ]] && alert "activity.queue backlog is $backlog (worker stuck or down?)"

# 4. Postgres: FAILED recommendations and an outbox that is not draining.
psql_q() { "${COMPOSE[@]}" exec -T postgres psql -U "$POSTGRES_USER" -d "${POSTGRES_DB:-fitness_db}" -tAc "$1" 2>/dev/null; }
failed="$(psql_q "SELECT count(*) FROM recommendations WHERE status = 'FAILED' AND updated_at > now() - interval '${FAILED_WINDOW}'")"
[[ -n "$failed" && "$failed" -gt "$FAILED_MAX" ]] && alert "$failed recommendation(s) FAILED in the last ${FAILED_WINDOW}"
stuck="$(psql_q "SELECT count(*) FROM outbox_events WHERE NOT published AND created_at < now() - interval '${OUTBOX_STUCK_MINUTES} minutes'")"
[[ -n "$stuck" && "$stuck" -gt 0 ]] && alert "$stuck outbox event(s) unpublished for over ${OUTBOX_STUCK_MINUTES} minutes"

# 5. Disk space on the host.
disk="$(df -P / | awk 'NR==2{gsub("%","",$5); print $5}')"
[[ "$disk" -ge 85 ]] && alert "root disk is ${disk}% full"

if ((${#alerts[@]})); then
    if [[ -n "${ALERT_WEBHOOK_URL:-}" ]]; then
        text="FitTrack ($(hostname)): $(printf '%s; ' "${alerts[@]}")"
        curl -fsS --max-time 10 -H 'Content-Type: application/json' \
            -d "$(python3 -c 'import json,sys; print(json.dumps({"text": sys.argv[1]}))' "$text")" \
            "$ALERT_WEBHOOK_URL" >/dev/null || echo "$(date -Is) could not reach ALERT_WEBHOOK_URL"
    fi
    exit 1
fi
echo "$(date -Is) OK"
