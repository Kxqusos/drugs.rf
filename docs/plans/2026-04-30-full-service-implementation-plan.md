# Drugs.rf Full Service Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build `drugs.rf` from an empty repository into a production-ready monorepo service for finding medicines in Russian pharmacies, selecting offers into a cart, building a route, and using a safe AI assistant for non-diagnostic medicine suggestions.

**Architecture:** Use a monorepo with a Next.js frontend, several FastAPI services, shared contracts, PostgreSQL schemas per domain, Redis for cache/rate limits/session support, Nginx as edge proxy, and observability through Prometheus, Loki, Alloy, and Grafana. Keep Kafka out of MVP unless a later throughput or durability requirement proves that Redis/background workers are insufficient.

**Tech Stack:** Next.js 16.2.4, TypeScript, Python 3.14.4, FastAPI, SQLAlchemy, PostgreSQL 17, Redis, Argon2, Docker Compose, GitLab CI/CD, Nginx, OpenRouter through the OpenAI-compatible Python client, Yandex Maps API, ref003 search source.

## 1. Non-Negotiable Decisions

- Real environment config lives only in root `.env`.
- No `.env` files are allowed inside `apps/`, `services/`, `packages/`, or `infra/`.
- Commit `.env.example` in the root with names and safe example values only.
- `docker-compose.yml` must use `${VAR:?required}` or `${VAR:-safe_default}` for every configurable value.
- Do not hardcode image tags, published ports, service ports, credentials, hostnames, feature flags, external URLs, model names, or log levels in Compose.
- Application code reads config from environment only through typed settings modules.
- Public frontend variables must be explicitly prefixed with `NEXT_PUBLIC_`.
- Never store access tokens in `localStorage`.
- Registration must require explicit acceptance of the privacy policy and user agreement.
- First site visit must show cookie-processing consent before optional analytics cookies are used.
- Registration must send a one-time email verification code; access/refresh tokens are issued only after code verification.
- The service is paid: free plan has 5 search requests per UTC day and no AI requests; tier 1 has 50 search requests and 5 AI requests per UTC day; tier 2 has unlimited search requests and 25 AI requests per UTC day.
- Paid subscription checkout uses YooKassa through the official Python SDK package `yookassa`.
- AI must never diagnose, prescribe, or claim a medicine is safe for a specific person.
- Anonymous search logs must not include `user_id`, email, phone, full IP, exact address, or raw free-text health descriptions.

## 2. Target Repository Layout

```txt
.
├── .env
├── .env.example
├── .gitignore
├── docker-compose.yml
├── AGENTS.md
├── README.md
├── apps/
│   └── web/
├── services/
│   ├── auth/
│   ├── search/
│   ├── cart/
│   ├── subscriptions/
│   ├── ai-assistant/
│   ├── analytics/
│   └── api-gateway/
├── packages/
│   ├── api-contracts/
│   └── ui-tokens/
├── infra/
│   ├── nginx/
│   ├── postgres/
│   ├── prometheus/
│   ├── loki/
│   ├── alloy/
│   └── grafana/
├── docs/
│   ├── initial.md
│   ├── architecture.md
│   ├── api.md
│   ├── env.md
│   └── plans/
└── tests/
    └── e2e/
```

## 3. Service Boundaries

### `apps/web`

Next.js frontend. Owns pages, client state, theme switching, search UI, AI chat UI, cart UI, route action, and rendering of pharmacy/map panels. It must call only `/api/v1/*` through Nginx/api-gateway, not internal service hostnames.

### `services/api-gateway`

FastAPI BFF/API gateway. Owns public OpenAPI aggregation, auth middleware, request ID creation, response envelope normalization, CORS, rate-limit integration, and proxy/orchestration calls to internal services.

### `services/auth`

Owns registration, privacy/user-agreement consent capture, one-time email verification codes, login, password hashing with Argon2id, refresh sessions, token issuance, logout, and current-user lookup.

### `services/search`

Owns medicine search orchestration, external source clients, normalization, pharmacy ranking, caching, source error handling, and returning the nearest 10 offers.

### `services/cart`

Owns per-user cart, selected pharmacy offer, quantity, offer freshness checks, and route build request handoff.

### `services/subscriptions`

Owns subscription plan state, YooKassa checkout payment creation, payment records, entitlement lookup, and daily search/AI quota counters. Search and AI execution must check this service before doing quota-limited work.

### `services/ai-assistant`

Owns OpenRouter calls, safety prompt, non-diagnostic response validation, suggested medicine/search buttons, and AI audit logs without sensitive identifiers.

### `services/analytics`

Owns anonymous search events, aggregation of frequent queries, metrics export, and retention jobs.

## 4. Runtime Request Flow

1. Browser opens `apps/web` through Nginx.
2. Web immediately shows cookie-processing consent and records it through `POST /api/v1/consents/cookie` after acceptance.
3. Web requests geolocation permission in the browser.
4. User searches medicine by text.
5. Web sends `POST /api/v1/search` with query and coordinates.
6. API gateway validates auth if present, assigns `request_id`, calls search service.
7. API gateway or search orchestration checks search quota through subscriptions before external source calls.
8. Search service checks Redis cache, then queries external sources.
9. Search service normalizes offers, ranks by distance/availability/price, returns up to 10 pharmacies.
10. API gateway records anonymous search event through analytics only when allowed by cookie consent.
11. User adds offer to cart through `POST /api/v1/cart/items`.
12. User builds route through `POST /api/v1/routes`.
13. Route endpoint calls Yandex Maps and returns route summary plus deep link.
14. AI chat calls are allowed only after subscriptions confirms a paid plan with remaining AI quota.

## 5. Root `.env` Contract

Create `.env.example` with this complete shape. The real `.env` stays local and uncommitted.

```dotenv
COMPOSE_PROJECT_NAME=drugs_rf
ENVIRONMENT=local
TZ=UTC

WEB_IMAGE=drugs-rf-web:local
WEB_HOST_PORT=3000
WEB_CONTAINER_PORT=3000
NEXT_PUBLIC_API_BASE_URL=http://localhost:8080/api/v1

API_GATEWAY_IMAGE=drugs-rf-api-gateway:local
API_GATEWAY_HOST_PORT=8080
API_GATEWAY_CONTAINER_PORT=8080
API_PUBLIC_BASE_URL=http://localhost:8080
API_INTERNAL_TIMEOUT_SECONDS=10
CORS_ALLOWED_ORIGINS=http://localhost:3000

AUTH_IMAGE=drugs-rf-auth:local
AUTH_CONTAINER_PORT=8101
AUTH_JWT_ISSUER=drugs.rf
AUTH_JWT_AUDIENCE=drugs.rf.web
AUTH_ACCESS_TOKEN_TTL_SECONDS=900
AUTH_REFRESH_TOKEN_TTL_SECONDS=2592000
AUTH_JWT_PRIVATE_KEY_B64=replace_me
AUTH_JWT_PUBLIC_KEY_B64=replace_me
ARGON2_TIME_COST=3
ARGON2_MEMORY_COST_KIB=65536
ARGON2_PARALLELISM=4
EMAIL_VERIFICATION_CODE_TTL_SECONDS=600
EMAIL_VERIFICATION_CODE_LENGTH=6
SMTP_HOST=replace_me
SMTP_PORT=587
SMTP_USERNAME=replace_me
SMTP_PASSWORD=replace_me
SMTP_FROM_EMAIL=no-reply@example.local
SMTP_USE_TLS=true

SEARCH_IMAGE=drugs-rf-search:local
SEARCH_CONTAINER_PORT=8102
SEARCH_CACHE_TTL_SECONDS=300
SEARCH_DEFAULT_RADIUS_KM=10
SEARCH_DEFAULT_LIMIT=10
REF003_BASE_URL=http://ref003.ru/index.php/search

CART_IMAGE=drugs-rf-cart:local
CART_CONTAINER_PORT=8103
CART_OFFER_MAX_AGE_SECONDS=900

AI_ASSISTANT_IMAGE=drugs-rf-ai-assistant:local
AI_ASSISTANT_CONTAINER_PORT=8104
OPENROUTER_API_KEY=replace_me
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=replace_me
AI_MAX_INPUT_CHARS=2000

ANALYTICS_IMAGE=drugs-rf-analytics:local
ANALYTICS_CONTAINER_PORT=8105
ANALYTICS_QUERY_RETENTION_DAYS=180

SUBSCRIPTIONS_IMAGE=drugs-rf-subscriptions:local
SUBSCRIPTIONS_CONTAINER_PORT=8106
SUBSCRIPTIONS_SERVICE_URL=http://subscriptions:8106
YOOKASSA_SHOP_ID=replace_me
YOOKASSA_SECRET_KEY=replace_me
YOOKASSA_RETURN_URL=http://localhost:3000/subscriptions/return
YOOKASSA_WEBHOOK_SECRET=replace_me
SUBSCRIPTION_TIER_1_PRICE_KOPEKS=0
SUBSCRIPTION_TIER_2_PRICE_KOPEKS=0

YANDEX_MAPS_API_KEY=replace_me
YANDEX_MAPS_BASE_URL=https://api-maps.yandex.ru

POSTGRES_IMAGE=postgres:17
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_DB=drugs_rf
POSTGRES_USER=drugs_rf
POSTGRES_PASSWORD=replace_me
DATABASE_URL=postgresql+asyncpg://drugs_rf:replace_me@postgres:5432/drugs_rf

REDIS_IMAGE=redis:latest
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=replace_me
REDIS_URL=redis://:replace_me@redis:6379/0

NGINX_IMAGE=nginx:latest
NGINX_HOST_PORT=80
NGINX_CONTAINER_PORT=80

PROMETHEUS_IMAGE=prom/prometheus:latest
PROMETHEUS_HOST_PORT=9090
PROMETHEUS_CONTAINER_PORT=9090
LOKI_IMAGE=grafana/loki:latest
LOKI_HOST_PORT=3100
LOKI_CONTAINER_PORT=3100
ALLOY_IMAGE=grafana/alloy:latest
GRAFANA_IMAGE=grafana/grafana:latest
GRAFANA_HOST_PORT=3001
GRAFANA_CONTAINER_PORT=3000
GRAFANA_ADMIN_USER=admin
GRAFANA_ADMIN_PASSWORD=replace_me

LOG_LEVEL=DEBUG
LOG_FORMAT=json
```

## 6. Docker Compose Rules

Every service must include `env_file: [.env]` and explicit `environment` mappings. Example pattern:

```yaml
services:
  api-gateway:
    image: ${API_GATEWAY_IMAGE:?required}
    build:
      context: ${API_GATEWAY_BUILD_CONTEXT:-./services/api-gateway}
    env_file:
      - .env
    environment:
      ENVIRONMENT: ${ENVIRONMENT:?required}
      LOG_LEVEL: ${LOG_LEVEL:?required}
      API_GATEWAY_CONTAINER_PORT: ${API_GATEWAY_CONTAINER_PORT:?required}
      AUTH_SERVICE_URL: ${AUTH_SERVICE_URL:?required}
      SEARCH_SERVICE_URL: ${SEARCH_SERVICE_URL:?required}
    ports:
      - "${API_GATEWAY_HOST_PORT:?required}:${API_GATEWAY_CONTAINER_PORT:?required}"
```

Compose must not contain literal credentials, API keys, model names, public host ports, container ports, image tags, database names, Redis passwords, external URLs, or log levels. If a value must be configurable, add it to root `.env.example` first.

## 7. Common HTTP Contract

All public API responses use one envelope.

Success:

```json
{
  "success": true,
  "data": {},
  "meta": {
    "request_id": "req_01J...",
    "trace_id": "01J...",
    "timestamp": "2026-04-30T09:00:00Z"
  }
}
```

Error:

```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": [
      {
        "field": "query",
        "reason": "Must contain at least 2 characters"
      }
    ]
  },
  "meta": {
    "request_id": "req_01J...",
    "trace_id": "01J...",
    "timestamp": "2026-04-30T09:00:00Z"
  }
}
```

Rules:

- JSON keys use `snake_case`.
- Times are UTC ISO 8601 strings.
- Entity IDs are UUID strings.
- Money uses integer kopeks: `price_kopeks`, `currency: "RUB"`.
- Coordinates use WGS84 decimal degrees: `lat`, `lon`.
- Distances use meters.
- Public list endpoints support `limit` and `cursor` only when pagination is needed.
- `request_id` is generated at edge/API gateway and propagated through `X-Request-ID`.
- `trace_id` comes from OpenTelemetry context.

Common error codes:

```txt
VALIDATION_ERROR
AUTH_REQUIRED
AUTH_INVALID_CREDENTIALS
AUTH_TOKEN_EXPIRED
AUTH_FORBIDDEN
RATE_LIMITED
EXTERNAL_SOURCE_UNAVAILABLE
OFFER_EXPIRED
AI_SAFETY_REFUSAL
SUBSCRIPTION_REQUIRED
QUOTA_EXCEEDED
NOT_FOUND
CONFLICT
INTERNAL_ERROR
```

## 8. Token Format

Use short-lived access JWTs and opaque refresh tokens.

Access token:

- Format: JWT JWS.
- Algorithm: `RS256`.
- Header: `{ "typ": "JWT", "alg": "RS256", "kid": "active-key-id" }`.
- TTL: `AUTH_ACCESS_TOKEN_TTL_SECONDS`, default 900 seconds.
- Transport: `Authorization: Bearer <jwt>` for service/API calls.
- Browser storage: HTTP-only secure cookie `drf_access` in production; memory-only fallback for local development.

Claims:

```json
{
  "iss": "drugs.rf",
  "aud": "drugs.rf.web",
  "sub": "user_uuid",
  "sid": "session_uuid",
  "typ": "access",
  "roles": ["user"],
  "scope": "search cart ai:chat",
  "iat": 1777539600,
  "nbf": 1777539600,
  "exp": 1777540500,
  "jti": "token_uuid"
}
```

Refresh token:

- Format: opaque random token, `drf_rt_<base64url_32_bytes>`.
- TTL: `AUTH_REFRESH_TOKEN_TTL_SECONDS`, default 30 days.
- Stored server-side only as Argon2id hash.
- Rotated on every refresh.
- Cookie: `drf_refresh`, `HttpOnly`, `Secure` in production, `SameSite=Lax`, path `/api/v1/auth`.

Auth response:

```json
{
  "success": true,
  "data": {
    "user": {
      "id": "uuid",
      "email": "user@example.com",
      "roles": ["user"]
    },
    "access_token_expires_at": "2026-04-30T09:15:00Z",
    "refresh_token_expires_at": "2026-05-30T09:00:00Z"
  },
  "meta": {
    "request_id": "req_01J...",
    "trace_id": "01J...",
    "timestamp": "2026-04-30T09:00:00Z"
  }
}
```

## 9. Public API Schema

Base path: `/api/v1`.

### Auth

`POST /auth/register`

Request:

```json
{
  "email": "user@example.com",
  "password": "StrongPassword123!",
  "privacy_policy_accepted": true,
  "user_agreement_accepted": true,
  "legal_documents_version": "2026-04-30"
}
```

Response data:

```json
{
  "email": "user@example.com",
  "email_verification_required": true,
  "code_expires_at": "2026-04-30T09:10:00Z"
}
```

The auth service sends a one-time code to the user's email. The password is stored with Argon2id only after validation; the verification code is stored server-side as a hash and expires after `EMAIL_VERIFICATION_CODE_TTL_SECONDS`.

`POST /auth/verify-email`

```json
{
  "email": "user@example.com",
  "code": "123456"
}
```

Returns the auth response and sets auth cookies after successful verification.

`POST /auth/resend-verification-code`

```json
{
  "email": "user@example.com"
}
```

Returns the same registration-started response and rate-limits repeated sends.

`POST /auth/login`

```json
{
  "email": "user@example.com",
  "password": "StrongPassword123!"
}
```

`POST /auth/refresh`

Uses `drf_refresh` cookie. Returns fresh access metadata and rotates refresh cookie.

`POST /auth/logout`

Revokes current refresh session and clears cookies.

`GET /auth/me`

Returns current authenticated user.

### Consent

`POST /consents/cookie`

```json
{
  "cookie_policy_accepted": true,
  "cookie_policy_version": "2026-04-30",
  "categories": ["necessary", "analytics"]
}
```

Records anonymous cookie-processing consent on first site visit. Analytics cookies and anonymous search aggregation may start only after consent includes `analytics`.

### Search

`GET /search/suggestions?q=нуроф&limit=8`

Response data:

```json
{
  "suggestions": [
    {
      "query": "Нурофен",
      "kind": "medicine"
    }
  ]
}
```

`POST /search`

Request:

```json
{
  "query": "Нурофен",
  "location": {
    "lat": 55.755864,
    "lon": 37.617698
  },
  "radius_km": 10,
  "limit": 10
}
```

Response data:

```json
{
  "search_id": "uuid",
  "normalized_query": "нурофен",
  "source_statuses": [
    {
      "source": "ref003",
      "status": "ok",
      "duration_ms": 420
    }
  ],
  "results": [
    {
      "offer_id": "uuid",
      "medicine": {
        "name": "Нурофен",
        "dosage": "200 мг",
        "form": "таблетки",
        "manufacturer": "Example"
      },
      "pharmacy": {
        "id": "uuid",
        "name": "Аптека N1",
        "address": "Москва, ул. Тверская, 1",
        "location": {
          "lat": 55.756,
          "lon": 37.618
        },
        "distance_meters": 400,
        "is_verified": true
      },
      "availability": "in_stock",
      "price_kopeks": 31200,
      "currency": "RUB",
      "source": "ref003",
      "last_seen_at": "2026-04-30T09:00:00Z"
    }
  ]
}
```

`GET /pharmacies/{pharmacy_id}`

Returns pharmacy details, coordinates, working hours if available, verification status, and latest known source timestamp.

### Cart

`GET /cart`

Returns current user's cart.

`POST /cart/items`

```json
{
  "offer_id": "uuid",
  "quantity": 1
}
```

`PATCH /cart/items/{item_id}`

```json
{
  "quantity": 2
}
```

`DELETE /cart/items/{item_id}`

Removes item.

### Routes

`POST /routes`

```json
{
  "pharmacy_id": "uuid",
  "origin": {
    "lat": 55.755864,
    "lon": 37.617698
  },
  "mode": "walking"
}
```

Response data:

```json
{
  "route_id": "uuid",
  "provider": "yandex_maps",
  "distance_meters": 900,
  "duration_seconds": 720,
  "mode": "walking",
  "map_url": "https://yandex.ru/maps/...",
  "expires_at": "2026-04-30T09:15:00Z"
}
```

### Subscriptions

`GET /subscriptions/me`

Returns current plan and daily quota limits.

`POST /subscriptions/checkout`

```json
{
  "plan": "tier_1"
}
```

Creates a YooKassa redirect payment for `tier_1` or `tier_2` and returns provider payment metadata plus `confirmation_url`.

### AI Assistant

`POST /ai/chat`

```json
{
  "conversation_id": "uuid-or-null",
  "message": "Болит горло, что можно без рецепта?"
}
```

Response data:

```json
{
  "conversation_id": "uuid",
  "reply": "Я не ставлю диагнозы. При легких симптомах можно обсудить с фармацевтом безрецептурные средства...",
  "disclaimer": "Информация не является медицинской рекомендацией. При сильных симптомах обратитесь к врачу.",
  "suggested_searches": [
    {
      "label": "Пастилки для горла",
      "query": "пастилки для горла"
    }
  ],
  "safety": {
    "diagnosis_detected": false,
    "refused": false
  }
}
```

### Analytics

`GET /analytics/frequent-queries?limit=10`

Returns anonymous aggregate query popularity.

### Health and Metrics

- `GET /health/live`
- `GET /health/ready`
- `GET /metrics`

## 10. Database Plan

Use one PostgreSQL database with schemas per domain:

- `auth.users`
- `auth.sessions`
- `auth.refresh_tokens`
- `auth.email_verification_codes`
- `auth.legal_consents`
- `search.medicines`
- `search.pharmacies`
- `search.offers`
- `search.source_observations`
- `cart.carts`
- `cart.cart_items`
- `subscription.user_subscriptions`
- `subscription.usage_counters`
- `subscription.payments`
- `ai.conversations`
- `ai.messages`
- `analytics.search_events`
- `analytics.cookie_consents`
- `analytics.frequent_queries_daily`

Rules:

- Use UUID primary keys.
- Use `created_at`, `updated_at`, and soft-delete timestamps where useful.
- Put unique constraints on normalized email, external source identifiers, and active cart item offer identity.
- Store only hashed refresh tokens.
- Store only hashed email verification codes.
- Store privacy policy, user agreement, and cookie policy document versions with consent timestamps.
- Store payment provider IDs and statuses separately from active subscription state.
- Store anonymous search query events with coarse location buckets only, not exact coordinates.
- Add Alembic migrations per backend service or a shared migration package with schema ownership clearly documented.

## 11. Logging and Observability

All services log JSON:

```json
{
  "timestamp": "2026-04-30T09:00:00Z",
  "level": "DEBUG",
  "service": "search",
  "request_id": "req_01J...",
  "trace_id": "01J...",
  "event": "external_source_request_finished",
  "source": "ref003",
  "duration_ms": 420,
  "status": "ok"
}
```

Never log passwords, tokens, API keys, raw refresh tokens, full Authorization headers, or full user health descriptions. Use OpenTelemetry traces for cross-service calls. Export Prometheus metrics for request count, latency, error count, external source latency, cache hit rate, AI refusal count, and route build failures.

## 12. Implementation Tasks

### Task 1: Repository Foundation

**Files:**

- Create: `.env.example`
- Modify: `.gitignore`
- Create: `docker-compose.yml`
- Create: `docs/env.md`
- Create: `docs/architecture.md`

**Steps:**

1. Add root `.env.example` using the contract in section 5.
2. Add `.env` to `.gitignore`.
3. Add initial `docker-compose.yml` with Nginx, web, api-gateway, auth, search, cart, ai-assistant, analytics, PostgreSQL, Redis, Prometheus, Loki, Alloy, Grafana.
4. Use only `${VAR:?required}` or documented `${VAR:-safe_default}` values in Compose.
5. Run `docker compose --env-file .env.example config`.
6. Expected: Compose renders without missing variable errors.
7. Commit: `chore: add repository foundation`.

### Task 2: Shared API Contracts

**Files:**

- Create: `packages/api-contracts/openapi.yaml`
- Create: `packages/api-contracts/schemas/common.yaml`
- Create: `packages/api-contracts/schemas/auth.yaml`
- Create: `packages/api-contracts/schemas/search.yaml`
- Create: `packages/api-contracts/schemas/cart.yaml`
- Create: `packages/api-contracts/schemas/ai.yaml`
- Create: `docs/api.md`

**Steps:**

1. Define response envelope, error envelope, token metadata, search result, route, cart, and AI response schemas.
2. Add all endpoints from section 9.
3. Validate OpenAPI with a CLI validator selected during implementation.
4. Commit: `docs: add public api contract`.

### Task 3: Python Service Template

**Files:**

- Create: `services/_template/pyproject.toml`
- Create: `services/_template/app/main.py`
- Create: `services/_template/app/settings.py`
- Create: `services/_template/app/logging.py`
- Create: `services/_template/app/http.py`
- Create: `services/_template/tests/test_health.py`

**Steps:**

1. Build a reusable FastAPI skeleton with typed settings, JSON logging, health endpoints, and request ID middleware.
2. Write health tests first.
3. Run service-local tests.
4. Copy the template into concrete backend services.
5. Commit: `chore: add fastapi service template`.

### Task 4: Auth Service

**Files:**

- Create: `services/auth/app/*`
- Create: `services/auth/tests/*`
- Create: `services/auth/migrations/*`

**Steps:**

1. Test registration validation, required privacy/user-agreement consent, duplicate email conflict, email code creation, email code verification, resend rate limiting, Argon2id password hashing, login failure, login success, refresh rotation, logout revocation, and `/me`.
2. Implement users, legal consent records, email verification code hashes, SMTP mail sending, sessions, refresh token hashes, JWT signing, cookie settings, and auth dependencies.
3. Expose internal token verification endpoint only on internal network if gateway needs it.
4. Commit: `feat: add auth service`.

### Task 5: Search Service

**Files:**

- Create: `services/search/app/*`
- Create: `services/search/tests/*`
- Create: `services/search/migrations/*`

**Steps:**

1. Test query validation, source timeout handling, normalization, duplicate offer merging, distance sorting, limit 10, cache hits, and anonymous event emission.
2. Implement ref003 client behind an interface.
3. Add source status reporting for partial failures.
4. Cache normalized search results in Redis by query and coarse location bucket.
5. Commit: `feat: add search service`.

### Task 6: Cart and Route Services

**Files:**

- Create: `services/cart/app/*`
- Create: `services/cart/tests/*`
- Create: route client module inside cart or gateway depending on final orchestration.

**Steps:**

1. Test add item, update quantity, delete item, expired offer rejection, and route request.
2. Implement cart tables and offer freshness check against search service.
3. Implement Yandex route client and response contract.
4. Commit: `feat: add cart and routing`.

### Task 6.5: Subscriptions and Usage Quotas

**Files:**

- Create: `services/subscriptions/app/*`
- Create: `services/subscriptions/tests/*`
- Create: `services/subscriptions/migrations/*`
- Modify: `.env.example`, `docker-compose.yml`, `packages/api-contracts/*`, `docs/*`

**Steps:**

1. Test free, tier 1, and tier 2 daily quota behavior before implementation.
2. Test YooKassa checkout client and checkout endpoint with fake provider adapters; do not make real payment requests in tests.
3. Implement plan quotas, daily usage check-and-increment, `/subscriptions/me`, `/subscriptions/checkout`, YooKassa SDK adapter, payment records, and Alembic migrations.
4. Wire `SUBSCRIPTIONS_SERVICE_URL`, `YOOKASSA_*`, and tier price settings through root `.env` and Compose only.
5. Commit: `feat: add subscription quota foundation`.

### Task 7: AI Assistant Service

**Files:**

- Create: `services/ai-assistant/app/*`
- Create: `services/ai-assistant/tests/*`

**Steps:**

1. Test refusal for diagnosis requests, prescription requests, contraindication-heavy questions, and unsafe claims.
2. Test safe response with disclaimer and `suggested_searches`.
3. Test subscription-required and AI quota-exceeded paths before calling OpenRouter.
4. Implement OpenRouter client using the OpenAI-compatible Python library.
5. Add safety prompt and output validation before returning to the user.
6. Commit: `feat: add ai assistant service`.

### Task 8: Analytics Service

**Files:**

- Create: `services/analytics/app/*`
- Create: `services/analytics/tests/*`
- Create: `services/analytics/migrations/*`

**Steps:**

1. Test anonymous event insert, PII rejection, query normalization, daily aggregation, and frequent query endpoint.
2. Implement retention cleanup by `ANALYTICS_QUERY_RETENTION_DAYS`.
3. Commit: `feat: add analytics service`.

### Task 9: API Gateway

**Files:**

- Create: `services/api-gateway/app/*`
- Create: `services/api-gateway/tests/*`

**Steps:**

1. Test public envelope normalization, auth middleware, CORS, rate limit behavior, service timeout mapping, and propagated request IDs.
2. Implement endpoint orchestration against internal services.
3. Expose `/api/v1/*` and `/metrics`.
4. Commit: `feat: add api gateway`.

### Task 10: Frontend Foundation

**Files:**

- Create: `apps/web/*`
- Create: `packages/ui-tokens/*`

**Steps:**

1. Add Next.js app with TypeScript.
2. Encode light/dark palettes from `docs/initial.md`.
3. Implement shell matching the reference: header, location selector, search bar, AI card, quick categories, pharmacy list, and map panel.
4. Test responsive layout and theme rendering.
5. Commit: `feat: add web foundation`.

### Task 11: Frontend Flows

**Files:**

- Modify: `apps/web/*`
- Create: `apps/web/tests/*`

**Steps:**

1. Implement first-visit cookie consent UI and cookie policy link.
2. Implement registration UI with separate privacy policy and user agreement checkboxes.
3. Implement email one-time-code verification UI.
4. Implement login UI.
5. Implement geolocation permission state.
6. Implement medicine search and loading/error/empty states.
7. Implement add-to-cart and route action.
8. Implement AI chat and suggested-search button handoff.
9. Add Playwright e2e tests for the complete user journey.
10. Commit: `feat: add user flows`.

### Task 12: Observability and CI/CD

**Files:**

- Create: `.gitlab-ci.yml`
- Create: `infra/prometheus/*`
- Create: `infra/loki/*`
- Create: `infra/alloy/*`
- Create: `infra/grafana/*`
- Create: `infra/nginx/*`

**Steps:**

1. Add GitLab stages: lint, test, build, compose-config, security-scan, e2e.
2. Add Nginx routing to web and API gateway.
3. Add Prometheus scrape config using env-driven service targets.
4. Add Loki/Alloy log collection.
5. Add Grafana dashboards for API latency, error rate, external source health, and search volume.
6. Commit: `ci: add observability and pipeline`.

## 13. MVP Acceptance Criteria

- `docker compose --env-file .env config` succeeds without hardcoded secrets or missing variables.
- User can register, log in, search a medicine, see up to 10 nearby pharmacy offers, add one to cart, and build a Yandex route.
- Registration requires privacy policy and user agreement acceptance.
- Registration sends a one-time email code and does not issue tokens until email verification succeeds.
- First site visit asks for cookie-processing consent before optional analytics cookies are used.
- AI assistant can return a safe disclaimer-backed suggestion and a clickable search query.
- AI assistant refuses diagnosis/prescription requests.
- Anonymous frequent queries are visible through API.
- All services expose health and metrics endpoints.
- GitLab pipeline runs tests and Compose config validation.
- Logs contain request IDs and debug details for external failures.
- No service has its own `.env`.

## 14. Deferred Until Proven Necessary

- Kafka event streaming.
- Payment or reservation workflow.
- Full pharmacy account/admin portal.
- Mobile application.
- Personalized medical recommendations.
- Storing full AI health conversations for analytics.
