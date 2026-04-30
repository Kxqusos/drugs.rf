# Public API Contract

The public API is defined in `packages/api-contracts/openapi.yaml`. It uses OpenAPI 3.1 and references domain schemas from `packages/api-contracts/schemas/`.

## Base Rules

- Base path: `/api/v1`.
- JSON keys use `snake_case`.
- All public JSON responses use the shared success/error envelope.
- Entity IDs are UUID strings.
- Timestamps are UTC ISO 8601 strings.
- Money is represented as integer kopeks and `currency: "RUB"`.
- Coordinates use WGS84 decimal degrees: `lat`, `lon`.
- Distances use meters.
- `X-Request-ID` is generated at the edge/API gateway and propagated to every service.

## Domains

- Auth: registration, one-time email verification code, login, refresh, logout, current user.
- Consent: first-visit cookie-processing consent.
- Search: suggestions, medicine search, pharmacy details.
- Cart: read cart, add/update/delete items.
- Routes: build a Yandex Maps route from user location to pharmacy.
- Subscriptions: current plan, daily search/AI quota visibility, and paid-plan checkout.
- AI Assistant: safe non-diagnostic chat response with suggested searches.
- Analytics: anonymous frequent-query aggregates.
- Health: liveness, readiness, Prometheus metrics.

## Token Contract

Access tokens are RS256 JWTs with `iss`, `aud`, `sub`, `sid`, `typ`, `roles`, `scope`, `iat`, `nbf`, `exp`, and `jti` claims. Refresh tokens are opaque `drf_rt_<base64url_32_bytes>` values stored server-side only as Argon2id hashes and rotated on refresh.

`POST /auth/register` requires separate `privacy_policy_accepted` and `user_agreement_accepted` fields plus a `legal_documents_version`. It starts registration and sends an email one-time code; tokens are issued only after `POST /auth/verify-email`.

`POST /consents/cookie` records anonymous cookie-processing consent on first site visit. Optional analytics cookies and anonymous search aggregation should start only after the `analytics` category is accepted.

`GET /subscriptions/me` returns the current paid plan and quota limits. `POST /subscriptions/checkout` creates a YooKassa redirect payment for `tier_1` or `tier_2`. Subscription enforcement is daily UTC: free users get 5 search requests and no AI requests; tier 1 gets 50 search requests and 5 AI requests; tier 2 gets unlimited search requests and 25 AI requests. API gateway and AI/search orchestration should call the internal subscription usage endpoint before executing quota-limited work.

## Validation

Run syntax validation:

```bash
ruby -e 'require "yaml"; ARGV.each { |path| YAML.load_file(path); puts "ok #{path}" }' packages/api-contracts/openapi.yaml packages/api-contracts/schemas/*.yaml
```

Run OpenAPI linting:

```bash
npx --yes @redocly/cli lint packages/api-contracts/openapi.yaml
```
