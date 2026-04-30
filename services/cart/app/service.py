from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from app.clients import RouteClient, SearchClient
from app.models import Cart
from app.repository import InMemoryCartRepository
from app.settings import Settings


class CartError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: list[dict[str, str]] | None = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


class Clock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class CartService:
    def __init__(
        self,
        settings: Settings,
        repository: InMemoryCartRepository,
        search_client: SearchClient,
        route_client: RouteClient,
        clock: Clock,
    ) -> None:
        self.settings = settings
        self.repository = repository
        self.search_client = search_client
        self.route_client = route_client
        self.clock = clock

    def get_cart(self, user_id: UUID) -> dict[str, object]:
        cart = self.repository.get_or_create_cart(user_id, self.clock.now())
        return {"cart": cart_response(cart)}

    def add_item(self, user_id: UUID, offer_id: UUID, quantity: int) -> dict[str, object]:
        self._validate_quantity(quantity)
        offer = self.search_client.get_offer(offer_id)
        now = self.clock.now()
        if offer is None or offer.last_seen_at + timedelta(seconds=self.settings.cart_offer_max_age_seconds) < now:
            raise CartError(409, "OFFER_EXPIRED", "Offer is expired or unavailable")
        cart = self.repository.add_item(user_id, offer_id, quantity, now)
        return {"cart": cart_response(cart)}

    def update_item(self, user_id: UUID, item_id: UUID, quantity: int) -> dict[str, object]:
        self._validate_quantity(quantity)
        cart = self.repository.update_item(user_id, item_id, quantity, self.clock.now())
        if cart is None:
            raise CartError(404, "NOT_FOUND", "Cart item was not found")
        return {"cart": cart_response(cart)}

    def delete_item(self, user_id: UUID, item_id: UUID) -> None:
        deleted = self.repository.delete_item(user_id, item_id, self.clock.now())
        if not deleted:
            raise CartError(404, "NOT_FOUND", "Cart item was not found")

    def build_route(self, pharmacy_id: UUID, origin: tuple[float, float], mode: str) -> dict[str, object]:
        if mode not in {"walking", "driving", "transit"}:
            raise CartError(422, "VALIDATION_ERROR", "Request validation failed", [{"field": "mode", "reason": "Invalid route mode"}])
        destination = self.search_client.get_pharmacy_location(pharmacy_id)
        if destination is None:
            raise CartError(404, "NOT_FOUND", "Pharmacy was not found")
        summary = self.route_client.build_route(origin, destination, mode)
        expires_at = self.clock.now() + timedelta(minutes=15)
        return {
            "route_id": str(uuid4()),
            "provider": "yandex_maps",
            "distance_meters": summary.distance_meters,
            "duration_seconds": summary.duration_seconds,
            "mode": mode,
            "map_url": summary.map_url,
            "expires_at": expires_at.isoformat(),
        }

    def _validate_quantity(self, quantity: int) -> None:
        if not 1 <= quantity <= 99:
            raise CartError(422, "VALIDATION_ERROR", "Request validation failed", [{"field": "quantity", "reason": "Must be between 1 and 99"}])


def cart_response(cart: Cart) -> dict[str, object]:
    return {
        "id": str(cart.id),
        "items": [
            {
                "id": str(item.id),
                "offer_id": str(item.offer_id),
                "quantity": item.quantity,
                "added_at": item.added_at.isoformat(),
            }
            for item in cart.items
        ],
        "updated_at": cart.updated_at.isoformat(),
    }
