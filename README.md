# AI Customer Support Flow

Docker Compose demo project for an automated customer support workflow in a cloud-style environment.

Detaljna dokumentacija na srpskom nalazi se u [`DOKUMENTACIJA.md`](DOKUMENTACIJA.md).

The app receives a support request, asks Claude to classify and prioritize it, stores a ticket in SQLite, and sends a Gmail SMTP response to the customer plus an optional notification to the support team.

## Architecture

- **Input channel:** FastAPI web form at `http://localhost:8000/` and JSON API at `POST /api/support-requests`
- **AI processing:** Anthropic Claude returns `category`, `priority`, `sentiment`, `summary`, and `suggested_reply`
- **Storage:** SQLite database at `data/support.db`
- **Notification:** Gmail SMTP via `smtp.gmail.com:587` with STARTTLS
- **Cloud/deployment:** Dockerfile and Docker Compose service with healthcheck

## Setup

1. Copy the environment example:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Fill in `.env`:

   ```text
   ANTHROPIC_API_KEY=your_real_anthropic_api_key
   SMTP_USERNAME=your_gmail_address@gmail.com
   SMTP_APP_PASSWORD=your_16_character_gmail_app_password
   SMTP_FROM=your_gmail_address@gmail.com
   SUPPORT_TEAM_EMAIL=team_or_your_test_email@gmail.com
   ```

   Gmail usually requires a Google App Password for SMTP. A regular Gmail password is not recommended and often will not work.

3. Run the app:

   ```powershell
   docker compose up --build
   ```

4. Open:

   ```text
   http://localhost:8000/
   ```

## API

Create support request:

```bash
curl -X POST http://localhost:8000/api/support-requests \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Ana Petrovic",
    "email": "ana@example.com",
    "subject": "Cannot access my account",
    "message": "I tried to reset my password but the reset link is not working."
  }'
```

List tickets:

```bash
curl http://localhost:8000/api/tickets
```

Health check:

```bash
curl http://localhost:8000/health
```

## Demo Script For Defense

1. Start the system with `docker compose up --build`.
2. Open the web form and submit a realistic support request.
3. Show the returned classification, priority, sentiment, summary, and suggested reply.
4. Open `/tickets` to show that the ticket was stored in SQLite.
5. Show the Gmail message/customer reply and support team notification.
6. Explain that API keys and SMTP credentials are stored in `.env`, not in source code.

## Local Tests

```powershell
pip install -r requirements.txt
pytest
```

Tests use mocked AI and email services, so they do not call Claude or Gmail.

## Reliability Notes

- If `ANTHROPIC_API_KEY` is missing or Claude fails, the app creates the ticket with a safe fallback response and stores the AI error.
- If SMTP fails, the app keeps the ticket and stores `email_status` plus `email_error` instead of crashing the request.
- The `data` directory is mounted as a Docker volume, so `support.db` remains after container restart.
