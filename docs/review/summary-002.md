## Handoff: `services/api-gateway/app/main.py` to `services/api-gateway/app/clients.py`

- Current file completed: `services/api-gateway/app/main.py` now enforces authenticated product access, reads access tokens from `Authorization` or `drf_access`, forwards auth cookies for gateway auth routes, returns contract statuses, preserves AI upstream error envelopes, and exposes the missing gateway routes from the public contract.
- Tests run: `cd services/api-gateway && uv run pytest tests/test_gateway_flow.py -q` (`18 passed in 0.33s`).
- Blocking dependency: default gateway clients/protocols still need the file-1 methods consumed by the new routes: `AuthClient.refresh/logout/me`, auth `PublicAuthResponse` cookie capture, `SearchClient.suggestions/pharmacy`, `CartClient.get_cart/update_item/delete_item`, `SubscriptionClient.current_subscription`, and `HttpAiClient.chat()` status error conversion.
- Next file: `services/api-gateway/app/clients.py`
