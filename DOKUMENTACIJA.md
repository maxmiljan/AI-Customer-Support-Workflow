# Dokumentacija aplikacije

Ova aplikacija je demo sistem za korisničku podršku koji prima zahtev korisnika, koristi AI model da analizira poruku, čuva rezultat kao tiket u SQLite bazi i šalje email odgovor korisniku, uz opciono obaveštenje timu podrške.

## Šta aplikacija radi

Korisnik otvara početnu stranicu i popunjava formu sa imenom, email adresom, temom i opisom problema. Backend zatim od tih podataka pravi `SupportRequest` objekat i šalje ga AI servisu.

AI servis analizira zahtev i vraća strukturisan rezultat:

- kategoriju problema, na primer naplata, tehnički problem, nalog, proizvod, žalba ili ostalo
- prioritet, na primer nizak, srednji, visok ili hitan
- sentiment korisnika
- kratak rezime za tim podrške
- predloženi email odgovor korisniku na srpskom

Nakon toga aplikacija pravi tiket u bazi, čuva originalnu poruku i AI analizu, pa pokušava da pošalje email. Ako email ili AI servis ne uspeju, aplikacija i dalje čuva tiket i beleži grešku, umesto da prekine ceo proces.

## Glavni tok rada

1. Korisnik pošalje zahtev preko forme na `/` ili JSON API-ja na `/api/support-requests`.
2. `app/main.py` primi zahtev i pozove `_create_ticket`.
3. `_create_ticket` poziva `SupportAI.analyze`.
4. `app/ai_service.py` šalje prompt Claude modelu preko Anthropic API-ja.
5. Model vraća JSON sa kategorijom, prioritetom, sentimentom, rezimeom i predloženim odgovorom.
6. Aplikacija čuva tiket u SQLite bazi preko SQLModel-a.
7. `app/email_service.py` šalje email korisniku i, ako je podešeno, timu podrške.
8. Korisnik može da vidi listu tiketa na `/tickets` i detalje tiketa na `/tickets/{ticket_id}`.

## Struktura projekta

### `app/main.py`

Glavni FastAPI fajl. U njemu se kreira aplikacija, montira `static` folder, podešava Jinja2 template sistem i definišu rute.

Najvažnije rute:

- `GET /` prikazuje formu za unos korisničkog zahteva
- `POST /` prima formu, kreira tiket i prikazuje rezultat
- `POST /api/support-requests` prima JSON zahtev i vraća JSON odgovor
- `GET /api/tickets` vraća sve tikete kao JSON
- `GET /api/tickets/{ticket_id}` vraća jedan tiket kao JSON
- `GET /tickets` prikazuje tablu tiketa
- `GET /tickets/{ticket_id}` prikazuje detalje tiketa
- `GET /health` služi za proveru da aplikacija radi

U ovom fajlu je i filter `sr_label`, koji tehničke vrednosti iz baze, kao što su `technical`, `urgent` ili `sent`, prikazuje korisniku kao srpske labele.

### `app/ai_service.py`

Sadrži logiku za rad sa AI modelom. Klasa `SupportAI` proverava da li postoji Anthropic API ključ, pravi prompt i šalje zahtev Claude modelu.

Ako API ključ nije podešen ili ako AI servis padne, koristi se fallback odgovor. To znači da aplikacija i dalje pravi tiket, ali kao izvor rezultata beleži `fallback`.

Važni delovi:

- `_build_prompt` pravi instrukcije za model
- `analyze` poziva model i parsira odgovor
- `parse_ai_result` izvlači JSON iz odgovora modela
- `_fallback` pravi rezervni odgovor kada AI nije dostupan
- `_heuristic_category` pokušava da proceni kategoriju po ključnim rečima

Model je podešen da rezime i predloženi odgovor vraća na srpskom.

### `app/email_service.py`

Zadužen je za slanje email poruka preko SMTP-a. Koristi standardni Python `EmailMessage` i `smtplib`.

Postoje dve vrste poruka:

- email korisniku, koji koristi `ticket.suggested_reply`
- email timu podrške, koji sadrži ID tiketa, korisnika, kategoriju, prioritet, sentiment, rezime i originalnu poruku

Ako je `EMAIL_DRY_RUN=true`, email se ne šalje stvarno, već aplikacija vraća status `dry_run`. Ako SMTP podešavanja nisu potpuna, vraća se status `skipped`.

### `app/config.py`

Definiše sva podešavanja aplikacije kroz Pydantic `BaseSettings`. Vrednosti se učitavaju iz `.env` fajla.

Najvažnija podešavanja:

- `APP_NAME` naziv aplikacije
- `DATABASE_URL` putanja do SQLite baze
- `ANTHROPIC_API_KEY` API ključ za Claude
- `ANTHROPIC_MODEL` naziv modela koji se koristi
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_APP_PASSWORD`, `SMTP_FROM` podešavanja za Gmail SMTP
- `SUPPORT_TEAM_EMAIL` email adresa tima podrške
- `EMAIL_DRY_RUN` kontrola da li se email stvarno šalje

Property `smtp_ready` proverava da li su sva potrebna SMTP polja popunjena.

### `app/database.py`

Sadrži podešavanje baze. Pravi SQLModel engine na osnovu `DATABASE_URL`, inicijalizuje tabele i obezbeđuje `get_session` dependency za FastAPI rute.

Ovaj fajl odvaja rad sa bazom od ostatka aplikacije, pa rute ne moraju direktno da znaju kako se engine pravi.

### `app/models.py`

Definiše SQLModel model `Ticket`, odnosno tabelu koja se čuva u bazi.

Tiket sadrži:

- podatke korisnika: ime, email, tema i poruka
- AI analizu: kategorija, prioritet, sentiment, rezime i predloženi odgovor
- informacije o AI izvoru i eventualnoj AI grešci
- status email slanja i eventualnu email grešku
- vreme kreiranja tiketa

### `app/schemas.py`

Sadrži Pydantic šeme i enum vrednosti koje aplikacija koristi za validaciju ulaza i izlaza.

Najvažnije klase:

- `Category` enum za kategoriju tiketa
- `Priority` enum za prioritet
- `Sentiment` enum za sentiment
- `SupportRequest` ulazni model za korisnički zahtev
- `AIResult` rezultat AI analize
- `TicketResponse` JSON odgovor za postojeći tiket
- `TicketCreateResponse` JSON odgovor nakon kreiranja tiketa

Ove šeme pomažu da API ima predvidljiv format i da FastAPI automatski validira podatke.

### `app/__init__.py`

Označava `app` folder kao Python paket. U ovom projektu sadrži samo kratak opis paketa.

## Frontend fajlovi

### `templates/index.html`

Početna stranica aplikacije. Prikazuje opis sistema, linkove ka tabli tiketa i health check ruti, kao i formu za unos novog zahteva.

Kada korisnik pošalje formu, ista stranica može da prikaže i rezultat: ID tiketa, rezime, kategoriju, prioritet, sentiment i status emaila.

### `templates/tickets.html`

Stranica sa listom svih tiketa. Svaki tiket se prikazuje kao kartica sa ID-jem, temom, rezimeom, prioritetom, kategorijom, sentimentom i statusom emaila.

Ako nema tiketa, prikazuje se prazno stanje i link nazad na formu.

### `templates/ticket_detail.html`

Stranica sa detaljima jednog tiketa. Prikazuje osnovne oznake tiketa, podatke korisnika, originalnu poruku, predloženi odgovor i eventualne greške AI ili email servisa.

### `static/styles.css`

CSS fajl za izgled aplikacije. Definiše boje, raspored, kartice, formu, hero sekcije, dugmad, čipove i responsive prikaz za manje ekrane.

## Konfiguracioni i deployment fajlovi

### `.env`

Lokalni fajl sa stvarnim podešavanjima i tajnama. Ovde se nalaze API ključevi, SMTP podaci i druga podešavanja za lokalno pokretanje.

Ovaj fajl ne treba deliti javno i zato je obično u `.gitignore`.

### `.env.example`

Primer konfiguracije bez stvarnih tajni. Služi da neko drugi zna koja polja treba da popuni u svom `.env` fajlu.

### `requirements.txt`

Lista Python biblioteka koje aplikacija koristi. Potrebna je za instalaciju zavisnosti pre lokalnog pokretanja ili testiranja.

### `Dockerfile`

Opisuje kako se pravi Docker image za aplikaciju. Tipično instalira zavisnosti, kopira kod i definiše komandu kojom se pokreće FastAPI server.

### `docker-compose.yml`

Definiše kako se aplikacija pokreće kroz Docker Compose. U njemu se podešavaju portovi, env fajl, volume za bazu i healthcheck.

Najčešća komanda za pokretanje je:

```powershell
docker compose up --build
```

### `.dockerignore`

Navodi fajlove i foldere koje Docker ne treba da kopira u image. Time image ostaje manji i čistiji.

### `.gitignore`

Navodi fajlove koje Git ne treba da prati, na primer `.env`, bazu, cache foldere i slične lokalne fajlove.

### `pytest.ini`

Podešavanje za pytest. Govori test runner-u gde su testovi i kako da ih pokrene.

## Testovi

### `tests/test_ai_service.py`

Testira parsiranje AI odgovora i fallback ponašanje kada Anthropic API ključ nije podešen.

### `tests/test_email_service.py`

Testira email servis, posebno ponašanje kada je uključen dry run ili kada SMTP nije podešen.

### `tests/test_support_flow.py`

Testira glavni tok aplikacije preko FastAPI test klijenta. Koristi lažne AI i email servise kako testovi ne bi stvarno zvali Claude ili Gmail.

## Podaci i generisani fajlovi

### `data/support.db`

SQLite baza u kojoj se čuvaju tiketi. Ako se aplikacija pokreće preko Docker Compose-a, `data` folder može biti mountovan kao volume kako bi baza ostala sačuvana posle restarta containera.

### `.pytest_cache/`

Cache folder koji kreira pytest. Nije deo poslovne logike aplikacije.

### `__pycache__/`

Python cache folderi sa kompajliranim `.pyc` fajlovima. Nastaju automatski kada se Python kod izvršava.

## Važna napomena o jeziku emaila

Email korisniku se šalje iz vrednosti `ticket.suggested_reply`. Ako je tiket kreiran pre nego što je prompt preveden na srpski, u bazi može ostati stari engleski odgovor. Novi tiketi, nakon restarta aplikacije ili containera, treba da imaju predloženi odgovor na srpskom.

Ako aplikacija radi u Dockeru posle promene koda, potrebno je ponovo izgraditi i pokrenuti container:

```powershell
docker compose up --build
```

## Kratak rezime arhitekture

Aplikacija je podeljena na jasne slojeve:

- FastAPI rute u `app/main.py`
- AI logika u `app/ai_service.py`
- Email logika u `app/email_service.py`
- Konfiguracija u `app/config.py`
- Baza u `app/database.py` i `app/models.py`
- Validacija i API šeme u `app/schemas.py`
- HTML prikaz u `templates/`
- Stilovi u `static/`

Ovakva podela olakšava održavanje, jer se promena u jednom delu sistema, na primer email slanje ili AI prompt, uglavnom radi u jednom fajlu.
