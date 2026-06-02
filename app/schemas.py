from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class Category(StrEnum):
    billing = "billing"
    technical = "technical"
    account = "account"
    product = "product"
    complaint = "complaint"
    other = "other"


class Priority(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"
    urgent = "urgent"


class Sentiment(StrEnum):
    positive = "positive"
    neutral = "neutral"
    negative = "negative"


class SupportRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    subject: str = Field(min_length=3, max_length=160)
    message: str = Field(min_length=10, max_length=5000)


class AIResult(BaseModel):
    category: Category = Category.other
    priority: Priority = Priority.medium
    sentiment: Sentiment = Sentiment.neutral
    summary: str = Field(default="Zahtev treba da pregleda član tima podrške.", max_length=1000)
    suggested_reply: str = Field(
        default=(
            "Hvala što ste kontaktirali podršku. Primili smo vaš zahtev i naš tim "
            "će ga uskoro pregledati."
        ),
        max_length=4000,
    )
    source: str = "fallback"
    error: str | None = None


class TicketResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    subject: str
    message: str
    category: Category
    priority: Priority
    sentiment: Sentiment
    summary: str
    suggested_reply: str
    ai_source: str
    ai_error: str | None
    email_status: str
    email_error: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TicketCreateResponse(BaseModel):
    ticket_id: int
    category: Category
    priority: Priority
    sentiment: Sentiment
    suggested_reply: str
    email_status: str
    ai_source: str
