from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4


@dataclass
class CartItem:
    offer_id: UUID
    quantity: int
    added_at: datetime
    id: UUID = field(default_factory=uuid4)


@dataclass
class Cart:
    user_id: UUID
    updated_at: datetime
    id: UUID = field(default_factory=uuid4)
    items: list[CartItem] = field(default_factory=list)
