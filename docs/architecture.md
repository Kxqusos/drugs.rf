# Architecture Overview

`drugs.rf` is a monorepo for a paid pharmacy search service. The system lets users register, share geolocation, search medicines, view the nearest pharmacy offers, add an offer to a cart, and build a route. An AI assistant can suggest search terms for low-risk over-the-counter scenarios, but it must not diagnose or prescribe and is available only on paid subscriptions.

## Monorepo Layout

- `apps/web/`: Next.js 16.2.4 TypeScript frontend.
- `services/api-gateway/`: public FastAPI API, response envelopes, CORS, auth middleware, request IDs.
- `services/auth/`: registration, legal consent capture, email code verification, login, Argon2id password hashing, JWT access tokens, refresh sessions.
- `services/search/`: medicine search orchestration, external source clients, normalization, ranking, Redis cache.
- `services/cart/`: selected offers, quantities, offer freshness checks, route handoff.
- `services/subscriptions/`: paid plan state, YooKassa checkout integration, entitlement lookup, and daily search/AI quota counters.
- `services/ai-assistant/`: OpenRouter integration, safety policy, suggested searches.
- `services/analytics/`: anonymous search events, frequent-query aggregation, retention.
- `packages/`: shared API contracts and UI tokens.
- `infra/`: Nginx, PostgreSQL, Prometheus, Loki, Alloy, Grafana, and deployment config.

## Request Flow

1. Browser loads `apps/web` through Nginx.
2. Frontend asks for browser geolocation.
3. User submits a medicine query to `/api/v1/search`.
4. API gateway validates the request, checks the user's daily search quota through `services/subscriptions`, attaches `X-Request-ID`, and calls `services/search`.
5. Search checks Redis, calls external sources, normalizes offers, ranks by distance and availability, and returns up to 10 pharmacies.
6. API gateway records an anonymous analytics event.
7. User adds an offer to cart and requests a route.
8. Route creation calls Yandex Maps and returns distance, duration, and a map URL.
9. AI requests are allowed only after `services/subscriptions` confirms a paid plan with remaining daily AI quota.

## Data and Observability

PostgreSQL 17 stores domain data with schemas per service. Redis stores cache, rate-limit counters, and short-lived runtime state. Services emit JSON logs with `request_id`, `trace_id`, `service`, `event`, and duration fields. Prometheus collects metrics, Loki stores logs, Alloy ships telemetry, and Grafana displays dashboards.

Cookie consent is requested immediately on first site visit and can be stored through the public consent API before authentication. Anonymous search logs may be used for "most frequent queries"; they must not include user IDs, emails, phone numbers, exact addresses, full IP addresses, or raw health descriptions.

Subscription quotas are enforced per UTC calendar day. The free plan allows 5 search requests per day and no AI requests. Tier 1 allows 50 search requests and 5 AI requests per day. Tier 2 allows unlimited search requests and 25 AI requests per day.

Paid-plan checkout uses the official YooKassa Python SDK package `yookassa`. The service stores provider payment IDs and statuses separately from subscription state; successful webhooks will activate or extend the user's plan in a later payment-finalization step.
