import json
import re
from typing import Any

from anthropic import Anthropic

from app.config import Settings
from app.schemas import AIResult, Category, Priority, Sentiment, SupportRequest


class SupportAI:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._client: Anthropic | None = None

    @property
    def client(self) -> Anthropic | None:
        if not self.settings.anthropic_api_key:
            return None
        if self._client is None:
            self._client = Anthropic(
                api_key=self.settings.anthropic_api_key,
                timeout=self.settings.anthropic_timeout_seconds,
            )
        return self._client

    def analyze(self, support_request: SupportRequest) -> AIResult:
        if self.client is None:
            return self._fallback(support_request, "ANTHROPIC_API_KEY is not configured.")

        try:
            prompt = self._build_prompt(support_request)
            response = self.client.messages.create(
                model=self.settings.anthropic_model,
                max_tokens=self.settings.anthropic_max_tokens,
                temperature=0.2,
                system=(
                    "Ti si asistent korisničke podrške. Analiziraj korisnički zahtev i vrati isključivo JSON sa kategorijom, "
                    "prioritetom, sentimentom, kratkim rezimeom i predlogom odgovora. Rezime i predlog odgovora moraju biti na srpskom. "
                    "Budi kratak i precizan, fokusiraj se na informacije koje su date."
                ),
                messages=[{"role": "user", "content": prompt}],
            )
            raw_text = self._response_text(response)
            return parse_ai_result(raw_text)
        except Exception as exc:  # The ticket flow must continue even if AI fails.
            return self._fallback(support_request, f"AI service failed: {exc}")

    def _build_prompt(self, support_request: SupportRequest) -> str:
        return f"""
Analiziraj ovaj zahtev korisničke podrške i vrati JSON objekat tačno sa ovim ključevima:
- category: jedna od vrednosti billing, technical, account, product, complaint, other
- priority: jedna od vrednosti low, medium, high, urgent
- sentiment: jedna od vrednosti positive, neutral, negative
- summary: jedna kratka rečenica na srpskom za tim podrške
- suggested_reply: ljubazan email odgovor korisniku na srpskom

Pravila:
- Polje suggested_reply mora biti na srpskom, čak i ako je originalna korisnikova poruka na engleskom.
- Vrednost urgent koristi samo za prekide rada, bezbednosne probleme, incidente koji blokiraju plaćanje ili veoma ljute žalbe.
- Ne izmišljaj detalje politike firme, povraćaje novca ili rokove isporuke.
- Ako nedostaju informacije, zatraži ih u predlogu odgovora.
- Vrati samo validan JSON, bez dodatnog teksta.

Korisnik:
Ime: {support_request.name}
Email: {support_request.email}
Tema: {support_request.subject}
Poruka:
{support_request.message}
""".strip()

    @staticmethod
    def _response_text(response: Any) -> str:
        parts: list[str] = []
        for block in getattr(response, "content", []):
            text = getattr(block, "text", None)
            if text:
                parts.append(text)
        return "\n".join(parts).strip()

    @staticmethod
    def _fallback(support_request: SupportRequest, error: str) -> AIResult:
        priority = Priority.urgent if _contains_any(support_request.message, ["urgent", "security", "hacked"]) else Priority.medium
        category = _heuristic_category(f"{support_request.subject} {support_request.message}")
        return AIResult(
            category=category,
            priority=priority,
            sentiment=Sentiment.neutral,
            summary=f"Korisnik prijavljuje: {support_request.subject}",
            suggested_reply=(
                f"Poštovani/a {support_request.name},\n\n"
                "Hvala što ste kontaktirali podršku. Primili smo vaš zahtev i otvorili "
                "tiket za naš tim. Specijalista podrške će pregledati detalje i javiti "
                "vam se sa sledećim koracima.\n\n"
                "Srdačan pozdrav,\nTim podrške"
            ),
            source="fallback",
            error=error,
        )


def parse_ai_result(raw_text: str) -> AIResult:
    payload = _extract_json_object(raw_text)
    data = json.loads(payload)
    return AIResult(
        category=Category(data.get("category", Category.other)),
        priority=Priority(data.get("priority", Priority.medium)),
        sentiment=Sentiment(data.get("sentiment", Sentiment.neutral)),
        summary=str(data.get("summary") or "Zahtev treba da pregleda član tima podrške."),
        suggested_reply=str(
            data.get("suggested_reply")
            or "Hvala što ste kontaktirali podršku. Primili smo vaš zahtev."
        ),
        source="claude",
        error=None,
    )


def _extract_json_object(raw_text: str) -> str:
    text = raw_text.strip()
    if text.startswith("{") and text.endswith("}"):
        return text

    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        return fenced.group(1)

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]

    raise ValueError("Claude response did not contain a JSON object.")


def _contains_any(text: str, needles: list[str]) -> bool:
    lowered = text.lower()
    return any(needle in lowered for needle in needles)


def _heuristic_category(text: str) -> Category:
    lowered = text.lower()
    if _contains_any(lowered, ["invoice", "payment", "refund", "billing", "charge"]):
        return Category.billing
    if _contains_any(lowered, ["password", "login", "account", "profile"]):
        return Category.account
    if _contains_any(lowered, ["bug", "error", "crash", "api", "technical"]):
        return Category.technical
    if _contains_any(lowered, ["angry", "complaint", "unhappy", "bad service"]):
        return Category.complaint
    if _contains_any(lowered, ["feature", "product", "plan"]):
        return Category.product
    return Category.other
