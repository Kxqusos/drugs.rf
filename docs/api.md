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

- Auth: registration, login, refresh, logout, current user.
- Search: suggestions, medicine search, pharmacy details.
- Cart: read cart, add/update/delete items.
- Routes: build a Yandex Maps route from user location to pharmacy.
- AI Assistant: safe non-diagnostic chat response with suggested searches.
- Analytics: anonymous frequent-query aggregates.
- Health: liveness, readiness, Prometheus metrics.

## Token Contract

Access tokens are RS256 JWTs with `iss`, `aud`, `sub`, `sid`, `typ`, `roles`, `scope`, `iat`, `nbf`, `exp`, and `jti` claims. Refresh tokens are opaque `drf_rt_<base64url_32_bytes>` values stored server-side only as Argon2id hashes and rotated on refresh.

## Validation

Run syntax validation:

```bash
ruby -e 'require "yaml"; ARGV.each { |path| YAML.load_file(path); puts "ok #{path}" }' packages/api-contracts/openapi.yaml packages/api-contracts/schemas/*.yaml
```

Run OpenAPI linting:

```bash
npx --yes @redocly/cli lint packages/api-contracts/openapi.yaml
```
