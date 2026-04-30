from uuid import UUID

from fastapi.testclient import TestClient

from app.main import create_app
from app.payments import YooKassaPaymentClient
from app.settings import Settings


class FakeConfiguration:
    calls: list[tuple[str, str]] = []

    @classmethod
    def configure(cls, shop_id: str, secret_key: str) -> None:
        cls.calls.append((shop_id, secret_key))


class FakePaymentApi:
    calls: list[tuple[dict[str, object], str]] = []

    @classmethod
    def create(cls, payload: dict[str, object], idempotency_key: str) -> dict[str, object]:
        cls.calls.append((payload, idempotency_key))
        return {
            "id": "2f82863e-000f-5000-8000-18d18d18d18d",
            "confirmation": {"confirmation_url": "https://yoomoney.ru/checkout/payments/v2/contract?orderId=abc"},
            "status": "pending",
        }


class FakeConfirmationResponse:
    confirmation_url = "https://yoomoney.ru/checkout/payments/v2/contract?orderId=object"


class FakePaymentResponse:
    id = "3f82863e-000f-5000-8000-18d18d18d18d"
    status = "pending"
    confirmation = FakeConfirmationResponse()


class FakeObjectPaymentApi:
    @classmethod
    def create(cls, payload: dict[str, object], idempotency_key: str) -> FakePaymentResponse:
        return FakePaymentResponse()


def test_yookassa_client_creates_redirect_payment_for_paid_plan():
    FakeConfiguration.calls.clear()
    FakePaymentApi.calls.clear()
    settings = Settings(
        yookassa_shop_id="shop_123",
        yookassa_secret_key="secret",
        yookassa_return_url="https://drugs.rf/subscriptions/return",
        subscription_tier_1_price_kopeks=29900,
    )
    client = YooKassaPaymentClient(settings, payment_api=FakePaymentApi, configuration=FakeConfiguration)

    payment = client.create_checkout_payment(UUID("11111111-1111-1111-1111-111111111111"), "tier_1")

    assert FakeConfiguration.calls == [("shop_123", "secret")]
    payload, idempotency_key = FakePaymentApi.calls[0]
    assert payload["amount"] == {"value": "299.00", "currency": "RUB"}
    assert payload["confirmation"] == {
        "type": "redirect",
        "return_url": "https://drugs.rf/subscriptions/return",
    }
    assert payload["metadata"] == {
        "user_id": "11111111-1111-1111-1111-111111111111",
        "plan": "tier_1",
    }
    assert idempotency_key == "11111111-1111-1111-1111-111111111111:tier_1"
    assert payment.provider == "yookassa"
    assert payment.confirmation_url == "https://yoomoney.ru/checkout/payments/v2/contract?orderId=abc"


def test_yookassa_client_reads_official_sdk_payment_response_object():
    settings = Settings(
        yookassa_shop_id="shop_123",
        yookassa_secret_key="secret",
        yookassa_return_url="https://drugs.rf/subscriptions/return",
        subscription_tier_1_price_kopeks=29900,
    )
    client = YooKassaPaymentClient(settings, payment_api=FakeObjectPaymentApi, configuration=FakeConfiguration)

    payment = client.create_checkout_payment(UUID("11111111-1111-1111-1111-111111111111"), "tier_1")

    assert payment.provider_payment_id == "3f82863e-000f-5000-8000-18d18d18d18d"
    assert payment.status == "pending"
    assert payment.confirmation_url == "https://yoomoney.ru/checkout/payments/v2/contract?orderId=object"


class FakePaymentClient:
    def __init__(self) -> None:
        self.calls: list[tuple[UUID, str]] = []

    def create_checkout_payment(self, user_id: UUID, plan: str):
        self.calls.append((user_id, plan))
        return type(
            "PaymentIntent",
            (),
            {
                "provider": "yookassa",
                "provider_payment_id": "2f82863e-000f-5000-8000-18d18d18d18d",
                "confirmation_url": "https://yoomoney.ru/checkout/payments/v2/contract?orderId=abc",
                "status": "pending",
            },
        )()


def test_checkout_endpoint_creates_yookassa_payment_for_authenticated_user():
    payment_client = FakePaymentClient()
    app = create_app(settings=Settings(), payment_client=payment_client)
    client = TestClient(app)

    response = client.post(
        "/subscriptions/checkout",
        headers={"X-User-ID": "11111111-1111-1111-1111-111111111111"},
        json={"plan": "tier_1"},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert payment_client.calls == [(UUID("11111111-1111-1111-1111-111111111111"), "tier_1")]
    assert data == {
        "provider": "yookassa",
        "provider_payment_id": "2f82863e-000f-5000-8000-18d18d18d18d",
        "confirmation_url": "https://yoomoney.ru/checkout/payments/v2/contract?orderId=abc",
        "status": "pending",
    }
