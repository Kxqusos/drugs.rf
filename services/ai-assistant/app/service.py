from __future__ import annotations

from uuid import UUID, uuid4

from app.clients import AiClient, SubscriptionClient
from app.settings import Settings


DISCLAIMER = "Информация не является медицинской рекомендацией. При сильных симптомах обратитесь к врачу."

DIAGNOSIS_MARKERS = (
    "диагноз",
    "поставь диагноз",
    "что у меня",
)
PRESCRIPTION_MARKERS = (
    "назначь",
    "пропиши",
    "дозиров",
    "антибиотик",
    "выпиши рецепт",
    "противопоказ",
)


class AiError(Exception):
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


class AiAssistantService:
    def __init__(self, settings: Settings, ai_client: AiClient, subscription_client: SubscriptionClient) -> None:
        self.settings = settings
        self.ai_client = ai_client
        self.subscription_client = subscription_client

    def chat(self, user_id: UUID, message: str, conversation_id: UUID | None = None) -> dict[str, object]:
        normalized_message = message.strip()
        if len(normalized_message) > self.settings.ai_max_input_chars:
            raise AiError(
                422,
                "VALIDATION_ERROR",
                "Request validation failed",
                [{"field": "message", "reason": f"Must be at most {self.settings.ai_max_input_chars} characters"}],
            )

        quota = self.subscription_client.check_and_increment(str(user_id), "ai")
        if not quota.allowed:
            if quota.reason == "quota_exceeded":
                raise AiError(429, "QUOTA_EXCEEDED", "Daily AI quota exceeded")
            raise AiError(402, "SUBSCRIPTION_REQUIRED", "AI assistant requires an active paid subscription")

        safety = analyze_safety(normalized_message)
        current_conversation_id = conversation_id or uuid4()
        if safety["refused"]:
            return {
                "conversation_id": str(current_conversation_id),
                "reply": refusal_reply(),
                "disclaimer": DISCLAIMER,
                "suggested_searches": [],
                "safety": safety,
            }

        completion = self.ai_client.chat(normalized_message)
        return {
            "conversation_id": str(current_conversation_id),
            "reply": completion.reply,
            "disclaimer": DISCLAIMER,
            "suggested_searches": sanitize_suggested_searches(completion.suggested_searches),
            "safety": safety,
        }


def analyze_safety(message: str) -> dict[str, bool]:
    lowered = message.lower()
    diagnosis_detected = any(marker in lowered for marker in DIAGNOSIS_MARKERS)
    prescription_detected = any(marker in lowered for marker in PRESCRIPTION_MARKERS)
    return {
        "diagnosis_detected": diagnosis_detected,
        "refused": diagnosis_detected or prescription_detected,
    }


def refusal_reply() -> str:
    return (
        "Я не ставлю диагнозы, не назначаю лечение и не подбираю дозировки. "
        "Если симптомы сильные, необычные или сохраняются, обратитесь к врачу."
    )


def sanitize_suggested_searches(items: list[dict[str, str]]) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    for item in items:
        label = str(item.get("label", "")).strip()
        query = str(item.get("query", "")).strip()
        if len(query) >= 2 and label:
            results.append({"label": label[:80], "query": query[:200]})
    return results[:5]
