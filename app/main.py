from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, desc, select

from app.ai_service import SupportAI
from app.config import Settings, get_settings
from app.database import get_session, init_db
from app.email_service import EmailNotifier
from app.models import Ticket
from app.schemas import SupportRequest, TicketCreateResponse, TicketResponse


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    init_db()
    yield


app = FastAPI(title="AI tok korisničke podrške", version="1.0.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

SR_LABELS = {
    "billing": "Naplata",
    "technical": "Tehnički problem",
    "account": "Nalog",
    "product": "Proizvod",
    "complaint": "Žalba",
    "other": "Ostalo",
    "low": "Nizak",
    "medium": "Srednji",
    "high": "Visok",
    "urgent": "Hitno",
    "positive": "Pozitivan",
    "neutral": "Neutralan",
    "negative": "Negativan",
    "dry_run": "Probni režim",
    "skipped": "Preskočeno",
    "sent": "Poslato",
    "failed": "Neuspešno",
    "not_sent": "Nije poslato",
    "fallback": "Rezervni odgovor",
    "claude": "Claude",
}


def sr_label(value: object) -> str:
    return SR_LABELS.get(str(value), str(value))


templates.env.filters["sr_label"] = sr_label


def get_ai_service(settings: Settings = Depends(get_settings)) -> SupportAI:
    return SupportAI(settings)


def get_email_notifier(settings: Settings = Depends(get_settings)) -> EmailNotifier:
    return EmailNotifier(settings)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index(request: Request, settings: Settings = Depends(get_settings)) -> HTMLResponse:
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "app_name": settings.app_name,
        },
    )


@app.post("/", response_class=HTMLResponse)
def submit_form(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    subject: str = Form(...),
    message: str = Form(...),
    session: Session = Depends(get_session),
    ai_service: SupportAI = Depends(get_ai_service),
    email_notifier: EmailNotifier = Depends(get_email_notifier),
    settings: Settings = Depends(get_settings),
) -> HTMLResponse:
    support_request = SupportRequest(name=name, email=email, subject=subject, message=message)
    ticket = _create_ticket(support_request, session, ai_service, email_notifier)
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "app_name": settings.app_name,
            "created_ticket": ticket,
        },
        status_code=201,
    )


@app.post("/api/support-requests", response_model=TicketCreateResponse, status_code=201)
def create_support_request(
    support_request: SupportRequest,
    session: Session = Depends(get_session),
    ai_service: SupportAI = Depends(get_ai_service),
    email_notifier: EmailNotifier = Depends(get_email_notifier),
) -> TicketCreateResponse:
    ticket = _create_ticket(support_request, session, ai_service, email_notifier)
    return TicketCreateResponse(
        ticket_id=ticket.id or 0,
        category=ticket.category,
        priority=ticket.priority,
        sentiment=ticket.sentiment,
        suggested_reply=ticket.suggested_reply,
        email_status=ticket.email_status,
        ai_source=ticket.ai_source,
    )


@app.get("/api/tickets", response_model=list[TicketResponse])
def list_tickets(session: Session = Depends(get_session)) -> list[Ticket]:
    return list(session.exec(select(Ticket).order_by(desc(Ticket.created_at))).all())


@app.get("/api/tickets/{ticket_id}", response_model=TicketResponse)
def get_ticket(ticket_id: int, session: Session = Depends(get_session)) -> Ticket:
    ticket = session.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Tiket nije pronađen")
    return ticket


@app.get("/tickets", response_class=HTMLResponse)
def ticket_list_page(request: Request, session: Session = Depends(get_session)) -> HTMLResponse:
    tickets = session.exec(select(Ticket).order_by(desc(Ticket.created_at))).all()
    return templates.TemplateResponse("tickets.html", {"request": request, "tickets": tickets})


@app.get("/tickets/{ticket_id}", response_class=HTMLResponse)
def ticket_detail_page(ticket_id: int, request: Request, session: Session = Depends(get_session)) -> HTMLResponse:
    ticket = session.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Tiket nije pronađen")
    return templates.TemplateResponse("ticket_detail.html", {"request": request, "ticket": ticket})


def _create_ticket(
    support_request: SupportRequest,
    session: Session,
    ai_service: SupportAI,
    email_notifier: EmailNotifier,
) -> Ticket:
    ai_result = ai_service.analyze(support_request)
    ticket = Ticket(
        name=support_request.name,
        email=str(support_request.email),
        subject=support_request.subject,
        message=support_request.message,
        category=ai_result.category,
        priority=ai_result.priority,
        sentiment=ai_result.sentiment,
        summary=ai_result.summary,
        suggested_reply=ai_result.suggested_reply,
        ai_source=ai_result.source,
        ai_error=ai_result.error,
    )
    session.add(ticket)
    session.commit()
    session.refresh(ticket)

    email_result = email_notifier.send_ticket_emails(ticket)
    ticket.email_status = email_result.status
    ticket.email_error = email_result.error
    session.add(ticket)
    session.commit()
    session.refresh(ticket)
    return ticket
