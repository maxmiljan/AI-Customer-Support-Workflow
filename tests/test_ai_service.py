from app.ai_service import SupportAI, parse_ai_result
from app.config import Settings
from app.schemas import Category, Priority, Sentiment, SupportRequest


def test_parse_ai_result_from_plain_json() -> None:
    result = parse_ai_result(
        """
        {
          "category": "technical",
          "priority": "high",
          "sentiment": "negative",
          "summary": "Customer cannot access the API.",
          "suggested_reply": "We are checking this for you."
        }
        """
    )

    assert result.category == Category.technical
    assert result.priority == Priority.high
    assert result.sentiment == Sentiment.negative
    assert result.source == "claude"


def test_parse_ai_result_from_fenced_json() -> None:
    result = parse_ai_result(
        """
        ```json
        {"category":"billing","priority":"medium","sentiment":"neutral","summary":"Invoice issue.","suggested_reply":"Thanks, we will review it."}
        ```
        """
    )

    assert result.category == Category.billing
    assert result.priority == Priority.medium


def test_ai_fallback_without_api_key() -> None:
    service = SupportAI(Settings(anthropic_api_key=None))
    request = SupportRequest(
        name="Ana Petrovic",
        email="ana@example.com",
        subject="Payment issue",
        message="I was charged twice for my subscription yesterday.",
    )

    result = service.analyze(request)

    assert result.source == "fallback"
    assert result.category == Category.billing
    assert result.error
