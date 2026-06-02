from app.config import Settings
from app.email_service import EmailNotifier
from app.models import Ticket
from app.schemas import Category, Priority, Sentiment


def _ticket() -> Ticket:
    return Ticket(
        id=12,
        name="Ana Petrovic",
        email="ana@example.com",
        subject="Cannot login",
        message="The login form returns an error.",
        category=Category.account,
        priority=Priority.high,
        sentiment=Sentiment.negative,
        summary="Customer cannot log in.",
        suggested_reply="Hello Ana, we are checking this.",
        ai_source="claude",
    )


def test_email_dry_run_skips_smtp() -> None:
    notifier = EmailNotifier(Settings(email_dry_run=True))

    result = notifier.send_ticket_emails(_ticket())

    assert result.status == "dry_run"
    assert result.error is None


def test_email_incomplete_config_is_recorded() -> None:
    notifier = EmailNotifier(Settings(email_dry_run=False, smtp_username=None))

    result = notifier.send_ticket_emails(_ticket())

    assert result.status == "skipped"
    assert "SMTP configuration" in (result.error or "")
