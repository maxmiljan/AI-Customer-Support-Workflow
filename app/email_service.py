import smtplib
from dataclasses import dataclass
from email.message import EmailMessage

from app.config import Settings
from app.models import Ticket


@dataclass(frozen=True)
class EmailResult:
    status: str
    error: str | None = None


class EmailNotifier:
    def __init__(self, settings: Settings):
        self.settings = settings

    def send_ticket_emails(self, ticket: Ticket) -> EmailResult:
        if self.settings.email_dry_run:
            return EmailResult(status="dry_run")
        if not self.settings.smtp_ready:
            return EmailResult(status="skipped", error="SMTP konfiguracija nije potpuna.")

        messages = [self._customer_message(ticket)]
        if self.settings.support_team_email:
            messages.append(self._team_message(ticket))

        try:
            with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=15) as smtp:
                smtp.starttls()
                smtp.login(self.settings.smtp_username, self.settings.smtp_app_password)
                for message in messages:
                    smtp.send_message(message)
            return EmailResult(status="sent")
        except Exception as exc:
            return EmailResult(status="failed", error=str(exc))

    def _customer_message(self, ticket: Ticket) -> EmailMessage:
        message = EmailMessage()
        message["Subject"] = f"Tiket podrške #{ticket.id}: {ticket.subject}"
        message["From"] = self.settings.smtp_from or self.settings.smtp_username or "support@example.com"
        message["To"] = ticket.email
        message.set_content(ticket.suggested_reply)
        return message

    def _team_message(self, ticket: Ticket) -> EmailMessage:
        message = EmailMessage()
        message["Subject"] = f"[{ticket.priority.upper()}] Novi tiket podrške #{ticket.id}: {ticket.subject}"
        message["From"] = self.settings.smtp_from or self.settings.smtp_username or "support@example.com"
        message["To"] = self.settings.support_team_email or ""
        message.set_content(
            "\n".join(
                [
                    f"ID tiketa: {ticket.id}",
                    f"Korisnik: {ticket.name} <{ticket.email}>",
                    f"Kategorija: {ticket.category}",
                    f"Prioritet: {ticket.priority}",
                    f"Sentiment: {ticket.sentiment}",
                    "",
                    f"Rezime: {ticket.summary}",
                    "",
                    "Originalna poruka:",
                    ticket.message,
                ]
            )
        )
        return message
