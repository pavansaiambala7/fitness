# FitTrack: AI Fitness Coaching Platform

FitTrack is a fitness tracking platform. You log workouts and get AI coaching for each one: diet guidance, a hydration plan, improvements and safety tips. You can also search a fitness knowledge base by meaning (semantic search, using RAG).

- **Backend**: a Python/FastAPI monolith, plus an async worker.
- **Frontend**: React 18 with Material UI.
- **Authentication**: Keycloak (OAuth2 Authorization Code flow with PKCE).
- **Events**: RabbitMQ, fed by a transactional outbox.
- **Storage**: PostgreSQL with pgvector for all data and the embeddings.

## Architecture

```
                         ┌──────────────────────────┐
   Browser ─────────────►│ frontend  (nginx :5173)  │  React SPA
      │   OAuth2 PKCE     │   /api/* ──► gateway      │
      │                   └────────────┬─────────────┘
      ▼                                │
┌───────────────┐                      ▼
│ keycloak      │◄─ JWKS ──┐  ┌──────────────────────┐
│ :8181         │          │  │ nginx gateway :80     │
└──────┬────────┘          │  └──────────┬───────────┘
       │                   │             ▼
       │            ┌──────┴──────────────────────────┐        ┌──────────────┐
       │            │ backend  FastAPI :8080           │        │ rabbitmq     │
       │            │  • JWT RS256 validation          │ publish│ fitness.events│
       │            │  • routers: users / activities / │───────►│ (topic)       │
       │            │    recommendations / rag         │        └──────┬───────┘
       │            │  • outbox relay (every 2 s)      │               │ activity.created
       │            └──────┬───────────────────────────┘               ▼
       │                   │ activity + outbox row      ┌───────────────────────────┐
       │                   │ in ONE transaction         │ worker (LangGraph)         │
       ▼                   ▼                            │ metrics → RAG → Gemini →   │
┌──────────────────────────────────────────┐            │ grounding check            │
│ postgres + pgvector                       │◄───────────┤ saves READY / FAILED       │
│  fitness_db: users, activities,           │            └───────────────────────────┘
│   recommendations, outbox_events,         │              DLQ: activity.dlq
│   knowledge_chunks (vector(384))          │
│  keycloak: Keycloak's own schema          │
└──────────────────────────────────────────┘
```

### Request flow

1. The SPA redirects to Keycloak. The user logs in (or registers), and the SPA receives a JWT.
2. `GET /api/users/me` auto-creates the profile from the JWT claims (`sub`, `email`, `given_name`, `family_name`).
3. `POST /api/activities` writes the activity **and** an `outbox_events` row in the same database transaction.
4. The outbox relay, running inside the backend, publishes unpublished events to `fitness.events` with routing key `activity.created` (persistent messages, publisher confirms).
5. The worker consumes from `activity.queue` (prefetch 1) and runs the coaching graph:
   - **calculate_metrics**: deterministic Python (kcal/min, intensity, protein, carbs, hydration).
   - **retrieve_passages**: pgvector cosine search over the knowledge base.
   - **generate_advice**: Gemini, through LangChain, returning structured JSON. On any failure it falls back to deterministic advice built from the metrics.
   - **check_grounding**: verifies that the computed protein and hydration numbers appear in the advice.
6. The recommendation is saved as `READY`, with `advice_source` (`llm` or `fallback`) and the profile values it used. Editing the workout, changing weight / calorie goal / fitness goal, or pressing Retry/Regenerate moves it back to `PENDING` and queues a new event. Failures retry up to 3 times, after which the recommendation is saved as `FAILED` with the error. Messages that can't be processed are dead-lettered to `activity.dlq`.

## Tech Stack

| Layer          | Technology                                                                 |
| -------------- | -------------------------------------------------------------------------- |
| Frontend       | React 18, Vite, React Router v6, Material UI v5, Redux Toolkit, Axios      |
| Authentication | Keycloak 26 (OAuth2 + PKCE S256), `keycloak-js`, RS256 JWT validated via JWKS |
| API            | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2                             |
| Messaging      | RabbitMQ 3 (topic exchange, DLQ), `aio-pika`, transactional outbox         |
| AI             | LangGraph, LangChain + Google Gemini, sentence-transformers (`all-MiniLM-L6-v2`) |
| Data           | PostgreSQL 16 + pgvector                                                   |
| Infrastructure | Docker Compose (7 containers), nginx                                       |

## Quick Start

Prerequisites: Docker with Compose v2, and about 4 GB of free disk space.

```bash
# 1. Configure environment
cp .env.example .env
# Edit .env and set FITNESS_GEMINI_API_KEY (https://aistudio.google.com/app/apikey).
# Without a valid key the worker still produces deterministic, metric-based advice.

# 2. Build and start everything
docker compose up --build
```

The first build takes a few minutes, because the embedding model is downloaded and baked into the backend image. The first start then migrates the database (Alembic) and indexes the knowledge base.

To run it on a real server with HTTPS, see **[DEPLOY.md](DEPLOY.md)**.

| Service             | URL                                  |
| ------------------- | ------------------------------------ |
| Web app             | http://localhost:5173                |
| API gateway (nginx) | http://localhost/api/… , http://localhost/health |
| API (direct, docs)  | http://localhost:8080/docs           |
| Keycloak admin      | http://localhost:8181 (admin / admin) |
| RabbitMQ management | http://localhost:15672 (guest / guest) |

### Keycloak setup

On first boot, the `fitness-oauth2` realm is **imported automatically** from [keycloak/realm-fitness.json](keycloak/realm-fitness.json). The import includes:

- a public client `fitness-frontend` with PKCE S256 and the redirect URI `http://localhost:5173/*`
- an audience mapper that puts `account` in the access token's `aud` claim, which the backend checks
- self-registration turned on
- a realm role `admin`

To start using the app:

1. Open http://localhost:5173. You are redirected to Keycloak.
2. Click **Register**, create an account, and you'll land on the dashboard.
3. Optional: to allow knowledge-base re-indexing, open the Keycloak admin console (http://localhost:8181), go to realm **fitness-oauth2** → Users → *your user* → Role mapping, and assign the `admin` role.

If you'd rather configure Keycloak by hand, create the same realm and client in the admin console: a public client, Standard flow, PKCE method S256, valid redirect URI `http://localhost:5173/*`, and web origin `http://localhost:5173`.

### Local frontend development

```bash
cd frontend
npm install
npm run dev   # http://localhost:5173, proxies /api to the gateway on http://localhost:80
```

## API Endpoints

Every endpoint except `/health` requires `Authorization: Bearer <access token>`. The user's identity comes **only** from the token's `sub` claim.

| Method | Path                                        | Description                                                        |
| ------ | ------------------------------------------- | ------------------------------------------------------------------ |
| GET    | `/health`                                   | Liveness check                                                     |
| POST   | `/api/users/register`                       | Find or create the caller's profile (`email`, `first_name`, `last_name`) |
| GET    | `/api/users/me`                             | Current profile; auto-created from JWT claims on first call        |
| GET    | `/api/users/{user_id}`                      | Profile by Keycloak id (403 unless it is the caller)               |
| PUT    | `/api/users/profile`                        | Update age, weight, height, calorie goal, fitness goal             |
| GET    | `/api/users/{user_id}/validate`             | `{"valid": true/false}` (403 unless it is the caller)              |
| POST   | `/api/activities`                           | Log an activity (activity and outbox event in one transaction)     |
| GET    | `/api/activities`                           | The caller's activities, newest first                              |
| GET    | `/api/activities/stats?period=&tz=`         | Totals, average kcal, streak, most common type, today vs calorie goal. `period` is `all`, `week` or `month` (with previous-period totals); `tz` is an IANA zone such as `Asia/Kolkata` used for days, streaks and periods |
| GET    | `/api/activities/{activity_id}`             | One activity (403 if not owned)                                    |
| PUT    | `/api/activities/{activity_id}`             | Edit an activity; its coaching is regenerated                      |
| DELETE | `/api/activities/{activity_id}`             | Delete an activity and its coaching                                |
| GET    | `/api/recommendations/user/{user_id}`       | The caller's recommendations, newest first (403 unless it is the caller) |
| GET    | `/api/recommendations/activity/{activity_id}` | Recommendation for one owned activity                            |
| POST   | `/api/recommendations/activity/{activity_id}/regenerate` | Retry failed coaching or regenerate advice (also recovers a workout that never got coaching) |
| GET    | `/api/recommendations/rag/chunks`           | All knowledge chunks (embeddings not included)                     |
| POST   | `/api/recommendations/rag/query`            | Semantic search `{query, max_results, min_score}`                  |
| POST   | `/api/recommendations/rag/reindex`          | Rebuild the index from `knowledge/` (requires the `admin` realm role) |
| GET    | `/api/recommendations/rag/stats`            | Chunk counts by category and source                                |

## Tests

The backend unit tests need no database, broker or AI model:

```bash
cd backend
pip install -r requirements.txt pytest
python -m pytest tests
```

## Configuration

The backend reads environment variables with the `FITNESS_` prefix (see [backend/app/config.py](backend/app/config.py)). The most useful ones are:

| Variable                     | Default                                              |
| ---------------------------- | ---------------------------------------------------- |
| `FITNESS_DATABASE_URL`       | `postgresql://fitness:fitness123@postgres:5432/fitness_db` |
| `FITNESS_KEYCLOAK_JWKS_URL`  | `http://keycloak:8080/realms/fitness-oauth2/protocol/openid-connect/certs` |
| `FITNESS_KEYCLOAK_ISSUER`    | `http://localhost:8181/realms/fitness-oauth2`        |
| `FITNESS_KEYCLOAK_AUDIENCE`  | `account`                                            |
| `FITNESS_RABBITMQ_URL`       | `amqp://guest:guest@rabbitmq:5672/`                  |
| `FITNESS_GEMINI_API_KEY`     | *(unset: the worker uses deterministic fallback advice)* |
| `FITNESS_GEMINI_MODEL`       | `gemini-3.5-flash-lite`                              |
| `FITNESS_EMBEDDING_MODEL`    | `sentence-transformers/all-MiniLM-L6-v2` (384-d)     |
| `FITNESS_KNOWLEDGE_BASE_PATH`| `./knowledge`                                        |
| `FITNESS_CORS_ORIGINS`       | `["http://localhost:5173"]`                          |

## Project Structure

```
fitness-app/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, lifespan (schema, model warm-up, KB seed, outbox relay)
│   │   ├── config.py            # Pydantic settings (FITNESS_ prefix)
│   │   ├── database.py          # engine, sessions, extensions + Alembic migrations on startup
│   │   ├── auth.py              # Keycloak JWKS cache + RS256 validation
│   │   ├── models/              # User, Activity, Recommendation, OutboxEvent, KnowledgeChunk
│   │   ├── schemas/             # Pydantic v2 request/response models
│   │   ├── routers/             # users, activities, recommendations (+ rag)
│   │   ├── services/            # activity_service, rag_service, coaching_graph, outbox_publisher
│   │   └── worker/consumer.py   # RabbitMQ consumer (python -m app.worker.consumer)
│   ├── Dockerfile
│   ├── migrations/              # Alembic migrations (alembic.ini next to them)
│   ├── requirements.in          # direct dependencies (edit this)
│   ├── requirements.txt         # pinned lock installed by the Dockerfile
│   └── nginx.conf               # API gateway config
├── frontend/
│   ├── src/
│   │   ├── App.jsx, main.jsx, theme.js
│   │   ├── services/            # api.js (axios), keycloak.js
│   │   ├── store/               # Redux Toolkit store + authSlice
│   │   ├── pages/               # Dashboard, Profile, Activities, LogActivity, Recommendations, KnowledgeBase
│   │   ├── components/          # Layout, ProtectedRoute, ActivityCard, RecommendationCard, StatsOverview, StreakDisplay
│   │   └── utils/activity.jsx   # activity icons/labels/formatters
│   ├── index.html, package.json, vite.config.js
│   ├── nginx.conf               # SPA server + /api proxy to the gateway
│   └── Dockerfile
├── knowledge/
│   ├── workouts/                # strength-training, cardio-exercises, flexibility-recovery
│   └── diet/                    # macronutrients, hydration-guide, pre-post-workout-nutrition
├── keycloak/realm-fitness.json  # realm + PKCE client, imported on first boot
├── docker/postgres/init.sql     # creates the keycloak database
├── deploy/                      # Caddyfile, backup and health-check scripts
├── docker-compose.yml           # local development
├── docker-compose.prod.yml      # production (HTTPS, no public internal ports)
├── .env.example
├── .env.production.example
├── DEPLOY.md
└── README.md
```

## Security Notes

- The backend validates RS256 signatures against Keycloak's JWKS, plus the issuer, audience and expiry. Keys are cached for 5 minutes, and an unknown `kid` triggers one immediate refetch, which handles key rotation.
- `X-User-ID` and similar headers are ignored. Every query is filtered by the token's `sub`.
- The access token lives only in memory in the SPA. It is never written to `localStorage`.
- There is no mock data anywhere. API errors reach the UI as real error messages.

## Developer

Built by **Pavan Sai Ambala** ([@pavansaiambala7](https://github.com/pavansaiambala7)).
