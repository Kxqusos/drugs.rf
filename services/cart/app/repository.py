from datetime import datetime
from uuid import UUID

from app.models import Cart, CartItem


class InMemoryCartRepository:
    def __init__(self) -> None:
        self.carts_by_user: dict[UUID, Cart] = {}

    def get_or_create_cart(self, user_id: UUID, now: datetime) -> Cart:
        cart = self.carts_by_user.get(user_id)
        if cart is None:
            cart = Cart(user_id=user_id, updated_at=now)
            self.carts_by_user[user_id] = cart
        return cart

    def add_item(self, user_id: UUID, offer_id: UUID, quantity: int, now: datetime) -> Cart:
        cart = self.get_or_create_cart(user_id, now)
        existing = next((item for item in cart.items if item.offer_id == offer_id), None)
        if existing:
            existing.quantity = quantity
        else:
            cart.items.append(CartItem(offer_id=offer_id, quantity=quantity, added_at=now))
        cart.updated_at = now
        return cart

    def update_item(self, user_id: UUID, item_id: UUID, quantity: int, now: datetime) -> Cart | None:
        cart = self.get_or_create_cart(user_id, now)
        item = next((candidate for candidate in cart.items if candidate.id == item_id), None)
        if item is None:
            return None
        item.quantity = quantity
        cart.updated_at = now
        return cart

    def delete_item(self, user_id: UUID, item_id: UUID, now: datetime) -> bool:
        cart = self.get_or_create_cart(user_id, now)
        original_count = len(cart.items)
        cart.items = [item for item in cart.items if item.id != item_id]
        if len(cart.items) == original_count:
            return False
        cart.updated_at = now
        return True
