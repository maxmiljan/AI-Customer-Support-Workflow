from datetime import UTC, datetime

from sqlmodel import Field, SQLModel

from app.schemas import Category, Priority, Sentiment


class Ticket(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(index=True, max_length=120)
    email: str = Field(index=True, max_length=254)
    subject: str = Field(index=True, max_length=160)
    message: str
    category: Category = Field(default=Category.other, index=True)
    priority: Priority = Field(default=Priority.medium, index=True)
    sentiment: Sentiment = Field(default=Sentiment.neutral, index=True)
    summary: str
    suggested_reply: str
    ai_source: str = Field(default="fallback", max_length=50)
    ai_error: str | None = None
    email_status: str = Field(default="not_sent", max_length=50)
    email_error: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)
