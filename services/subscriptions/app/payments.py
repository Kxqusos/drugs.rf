from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.settings import Settings


@dataclass(frozen=True)
class PaymentIntent:
    provider: str
    provider_payment_id: str
    confirmation_url: str
    status: str


class YooKassaPaymentClient:
    def __init__(self, settings: Settings, payment_api: Any | None = None, configuration: Any | None = None) -> None:
        self.settings = settings
        if payment_api is None or configuration is None:
            from yookassa import Configuration, Payment

            payment_api = payment_api or Payment
            configuration = configuration or Configuration
        self.payment_api = payment_api
        self.configuration = configuration

    def create_checkout_payment(self, user_id: UUID, plan: str) -> PaymentIntent:
        price_kopeks = self._price_for_plan(plan)
        self.configuration.configure(self.settings.yookassa_shop_id, self.settings.yookassa_secret_key)
        payload = {
            "amount": {
                "value": kopeks_to_decimal_string(price_kopeks),
                "currency": "RUB",
            },
            "confirmation": {
                "type": "redirect",
                "return_url": self.settings.yookassa_return_url,
            },
            "capture": True,
            "description": f"drugs.rf subscription {plan}",
            "metadata": {
                "user_id": str(user_id),
                "plan": plan,
            },
        }
        idempotency_key = f"{user_id}:{plan}"
        payment = self.payment_api.create(payload, idempotency_key)
        return PaymentIntent(
            provider="yookassa",
            provider_payment_id=str(read_value(payment, "id")),
            confirmation_url=str(read_value(read_value(payment, "confirmation"), "confirmation_url")),
            status=str(read_value(payment, "status")),
        )

    def _price_for_plan(self, plan: str) -> int:
        if plan == "tier_1":
            return self.settings.subscription_tier_1_price_kopeks
        if plan == "tier_2":
            return self.settings.subscription_tier_2_price_kopeks
        raise ValueError("Only paid subscription plans can create checkout payments")


def kopeks_to_decimal_string(value: int) -> str:
    return f"{value / 100:.2f}"


def read_value(source: Any, key: str) -> Any:
    if isinstance(source, dict):
        return source[key]
    return getattr(source, key)
