from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from app.ai_service import SupportAI
from app.config import Settings
from app.database import get_session
from app.email_service import EmailNotifier, EmailResult
from app.main import app, get_ai_service, get_email_notifier
from app.schemas import AIResult, Category, Priority, Sentiment, SupportRequest


class FakeAI(SupportAI):
    def __init__(self) -> None:
        super().__init__(Settings(anthropic_api_key=None))

    def analyze(self, support_request: SupportRequest) -> AIResult:
        return AIResult(
            category=Category.technical,
            priority=Priority.high,
            sentiment=Sentiment.negative,
            summary="Customer reports a technical issue.",
            suggested_reply=f"Hello {support_request.name}, we are checking the issue.",
            source="claude",
        )


class FakeEmail(EmailNotifier):
    def __init__(self) -> None:
        super().__init__(Settings(email_dry_run=True))

    def send_ticket_emails(self, ticket) -> EmailResult:  # noqa: ANN001
        return EmailResult(status="sent")


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    def override_session() -> Generator[Session, None, None]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_ai_service] = lambda: FakeAI()
    app.dependency_overrides[get_email_notifier] = lambda: FakeEmail()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def test_health(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_support_request_full_flow(client: TestClient) -> None:
    response = client.post(
        "/api/support-requests",
        json={
            "name": "Ana Petrovic",
            "email": "ana@example.com",
            "subject": "API error",
            "message": "The customer API returns a 500 error every time I send a request.",
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["ticket_id"] == 1
    assert payload["category"] == "technical"
    assert payload["priority"] == "high"
    assert payload["email_status"] == "sent"

    tickets = client.get("/api/tickets").json()
    assert len(tickets) == 1
    assert tickets[0]["ai_source"] == "claude"


def test_ticket_detail_404(client: TestClient) -> None:
    response = client.get("/api/tickets/999")

    assert response.status_code == 404
