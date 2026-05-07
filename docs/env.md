# Environment Configuration

`drugs.rf` uses one real environment file: root `.env`. Do not create service-local `.env` files in `apps/`, `services/`, `packages/`, or `infra/`.

## Files

- `.env`: local or deployment secrets and runtime values. This file is ignored by git.
- `.env.example`: committed template with every required variable and safe placeholder values.
- `docker-compose.yml`: reads all configurable values through `${...}` interpolation.

For local validation without secrets, run:

```bash
docker compose --env-file .env.example config
```

For real local execution, copy `.env.example` to `.env` and replace every `replace_me`.
First-party application images are built locally by Compose. Rebuild them after source changes:

```bash
docker compose --env-file .env up --build
```

## Variable Groups

- Compose/runtime: `COMPOSE_PROJECT_NAME`, `ENVIRONMENT`, `TZ`.
- Frontend/API: `WEB_*`, `NEXT_PUBLIC_API_BASE_URL`, `API_GATEWAY_*`, `CORS_ALLOWED_ORIGINS`.
- Backend services: `AUTH_*`, `SEARCH_*`, `CART_*`, `SUBSCRIPTIONS_*`, `AI_ASSISTANT_*`, `ANALYTICS_*`.
- Email verification: `EMAIL_VERIFICATION_*`, `SMTP_*`.
- Payments/subscriptions: `YOOKASSA_*`, `SUBSCRIPTION_TIER_*_PRICE_KOPEKS`.
- External APIs: `OPENROUTER_*`, `YANDEX_API_KEY`, `YANDEX_MAPS_BASE_URL`, `REF003_BASE_URL`.
- Storage: `POSTGRES_*`, `DATABASE_URL`, `REDIS_*`, `REDIS_URL`.
- Observability: `PROMETHEUS_*`, `LOKI_*`, `ALLOY_*`, `GRAFANA_*`, `LOG_LEVEL`, `LOG_FORMAT`.

## Compose Rules

All image names, ports, URLs, credentials, model names, log settings, and service timeouts must come from root `.env`. Use `${VAR:?required}` for required values. Use defaults only for safe non-secret values and document them next to the variable.

Never commit real secrets. If a new setting is needed, add it to `.env.example`, wire it in Compose, and document it here in the same change.
