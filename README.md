# SmartSpend
Personal Expense Tracker | React · Tailwind CSS · FastAPI · PostgreSQL

SmartSpend is a self-hosted, multi-user application for tracking expenses, income, savings goals, budgets and financial health in Indian rupees. Financial records are persisted in PostgreSQL. The frontend does not use hardcoded account data or cache account reports. Optional offline transaction drafts are encrypted locally using a separate passphrase.

## Quick start (Windows / macOS / Linux)
Requirements: Docker Desktop (or Docker Engine + the Compose plugin).

1. Extract this project. Open a terminal in the **SmartSpend** directory.
2. Copy the environment template:
   - PowerShell: `Copy-Item .env.example .env`
   - Bash: `cp .env.example .env`
3. Edit `.env`. Replace `POSTGRES_PASSWORD` with a long unique password and `JWT_SECRET` with a strong random secret of at least 32 characters. You can generate either with `python -c "import secrets; print(secrets.token_hex(32))"`. Keep the local development values for the other settings. Docker Compose passes PostgreSQL credentials separately so special characters such as `@` are supported. If a password contains a literal dollar sign, quote the value with single quotes in `.env` to prevent Compose interpolation.
4. Run:
   ```sh
   docker compose up --build -d
   docker compose ps
   ```
5. Open **http://localhost:8080** and register an account.
6. Start entering your own transactions from the Dashboard. New accounts start with no financial records.
7. Open **http://localhost:8080/api/docs** for interactive Swagger documentation.
8. For forgot-password testing, open **http://localhost:8025** (Mailpit) to read the reset email. Mailpit is a local development inbox, not a public email delivery service.

Stop containers with `docker compose down`. Records persist in the named PostgreSQL volume. Do not run `docker compose down -v` unless you intend to permanently erase that database.

## Mobile and personal finance update

* Mobile navigation: Home, History, Add, Analytics, Profile. The menu still provides all other pages. Mobile transactions render as readable lists instead of wide tables.
* Quick entry: today's date and UPI are initially selected; expand date/notes or change the payment method. Automatic classification uses the most recent matching normalized description in the current user's last 300 transactions, then falls back to rules. Manual category selection always wins.
* Settings → Custom categories: add or rename private expense and income categories. They work with transactions, budgets, recurring schedules and reports. An in-use category cannot be deleted or change type.
* Credit cards: record **manual** outstanding balance, statement amount due and next payment date. Cards do not connect to banks, ask for card numbers, or automatically add expenses. Update balances after purchases/payments or a new statement.
* Spending comparison: the month containing the selected end date versus the equivalent prior-month dates, even for a custom date range.
* Settings → Offline expense entry: choose a separate passphrase (minimum 12 characters) and unlock before disconnecting. Keep a signed-in tab open to record new transactions offline. Pending drafts are encrypted individually with AES-GCM and PBKDF2-SHA256 (600,000 iterations); plaintext and keys are not written to disk. The vault locks on reload; open the site online, sign in if necessary, and unlock to recover drafts. No offline login, cached dashboard, bank sync, or full PWA app-shell cache is provided. Reconnecting syncs unlocked drafts; Settings also has Sync now and individual discard. Status messages distinguish queued vs recorded transactions. Losing the passphrase or disabling/clearing the vault loses unsynced drafts.
* Server receipts enforce per-user UUID idempotency; deleted transactions cannot be recreated by retries. Clearing records increments the account generation, invalidating previous drafts even on another device. Logout/session expiration and account deletion clear the device vault. A strong passphrase helps protect draft ciphertext at rest; it cannot protect unlocked drafts against malicious browser extensions or a compromised site.
* Local upgrade: pull the latest code, then run `docker compose up --build -d`. The migrate service adds the new tables and nullable references without deleting existing records. Do not remove the database volume. See [VERCEL.md](VERCEL.md) for hosted upgrades.

## Architecture

```mermaid
flowchart LR
  Browser[React + Tailwind + Recharts] -->|Axios / same-origin REST + HttpOnly cookie| Nginx
  Nginx --> FastAPI[FastAPI API controllers]
  FastAPI --> Auth[JWT + Bcrypt Security]
  FastAPI --> Schemas[Pydantic schemas]
  FastAPI --> Service[Financial services]
  Service --> Pandas[Analytics and reports]
  Auth --> ORM[SQLAlchemy]
  Service --> ORM
  ORM --> DB[(PostgreSQL 16)]
  Worker[Recurring worker] --> ORM
  FastAPI --> SMTP[SMTP / Mailpit]
```

The React app separates pages, components, context, layout and API services. The FastAPI app separates routes, schemas, services, security, and persistence. Nginx serves the optimized SPA and proxies the API under the same origin. A one-time migrate service applies versioned Alembic migrations and seeds reference categories. The recurring worker runs every minute.

### Project layout

```
SmartSpend/
├── frontend/
│   ├── src/
│   │   ├── components/      # Charts, dialogs, forms, tables, UI primitives
│   │   ├── context/         # Auth/session, reference data, theme, notifications
│   │   ├── layouts/         # Sidebar, header, budget-alert popover
│   │   ├── pages/           # Auth, dashboard, transactions, income, planning, recurring, analytics, profile
│   │   ├── services/        # Axios client, authenticated report downloads
│   │   ├── utils/           # INR and India-local date formatting
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── styles.css
│   ├── nginx.conf
│   ├── package.json / package-lock.json
│   ├── vite.config.js
│   ├── tailwind.config.js
│   └── Dockerfile
├── backend/
│   ├── app/
│   │   ├── api/              # REST endpoints and authorization dependencies
│   │   ├── core/             # Settings, time, password/JWT security
│   │   ├── database/         # SQLAlchemy engine and reference seed
│   │   ├── models/           # Normalized relational tables
│   │   ├── schemas/          # Request and response contracts
│   │   ├── services/         # Financial calculations, reports, email, recurring rules
│   │   ├── main.py
│   │   └── worker.py
│   ├── migrations/           # Alembic version-controlled migrations
│   ├── tests/
│   ├── alembic.ini
│   ├── requirements.txt
│   └── Dockerfile
├── .env.example
├── docker-compose.yml
└── README.md
```

## Database schema

All user-specific resources have indexed user ownership. Monetary columns use PostgreSQL `NUMERIC(14,2)` and Python `Decimal`; chart presentation alone converts amounts to JavaScript numbers. Categories and payment methods are global seeded reference tables. Times are stored as timezone-aware timestamps and transaction dates are calendar dates.

| Table | Key columns and constraints |
|---|---|
| users | id PK, unique email, name, password_hash, created_at, updated_at |
| categories | id PK, unique name, type (income or expense) |
| payment_methods | id PK, unique name |
| transactions | id PK, user FK, category FK, payment FK, amount > 0, type, transaction_date, description, notes, recurring_id FK (nullable), occurrence_date, timestamps; unique recurring occurrence and composite user/date/type/category indexes |
| budgets | id PK, user FK, nullable category FK (overall budget), amount > 0, month (normalized to first day), timestamps; unique user/month/category and partial unique overall budget |
| savings_goals | id PK, user FK, name, target_amount > 0, current_amount >= 0, target_date, timestamps |
| recurring_transactions | id PK, user/category/payment FKs, amount, type, description, notes, frequency, start_date, next_due_date, active, timestamps |
| auth_sessions | JWT session ID PK, user FK, expires_at; logout revokes server-side session |
| password_reset_tokens | SHA-256 token hash PK, user FK, expires_at |

```mermaid
erDiagram
  USERS ||--o{ TRANSACTIONS : owns
  USERS ||--o{ BUDGETS : sets
  USERS ||--o{ SAVINGS_GOALS : sets
  USERS ||--o{ RECURRING_TRANSACTIONS : owns
  USERS ||--o{ AUTH_SESSIONS : authenticates
  USERS ||--o{ PASSWORD_RESET_TOKENS : recovers
  CATEGORIES ||--o{ TRANSACTIONS : classifies
  CATEGORIES ||--o{ BUDGETS : limits
  CATEGORIES ||--o{ RECURRING_TRANSACTIONS : classifies
  PAYMENT_METHODS ||--o{ TRANSACTIONS : pays
  PAYMENT_METHODS ||--o{ RECURRING_TRANSACTIONS : pays
  RECURRING_TRANSACTIONS ||--o{ TRANSACTIONS : generates
```

## API contract

Prefix: `/api`. Auth sets an HttpOnly JWT session cookie; protected browser requests automatically include it using Axios. Swagger can authenticate by calling register or login and then using the same browser's cookie. Unauthorized records return 404. Validation failures return 422; conflicts 409.

| Method | Path | Description |
|---|---|---|
| GET | /health | Health check / database connectivity |
| POST | /auth/register | Register and create authenticated session |
| POST | /auth/login | Login |
| POST | /auth/logout | Revoke session and clear cookie |
| POST | /auth/forgot-password | Send a single-use reset link (generic response) |
| POST | /auth/reset-password | Consume valid reset token and revoke sessions |
| GET, PUT | /users/me | View/update profile; requires password for email change |
| DELETE | /users/me | Permanently delete your account and associated data; current password and DELETE confirmation required |
| DELETE | /users/me/financial-data | Clear all financial records only; current password and CLEAR confirmation required |
| PUT | /users/me/password | Change password; revoke other sessions |
| GET | /reference | Categories and the three supported payment methods (UPI, Cash, Credit Card) |
| POST | /transactions/suggest-category | Suggest a category from description and entry type |
| GET, POST | /transactions | Filter/search/paginate or create transactions |
| GET, PUT, DELETE | /transactions/{id} | Read/update/delete owned transaction |
| GET | /income | Filtered, paginated income history |
| GET, POST | /budgets | List monthly budgets with usage or create |
| PUT, DELETE | /budgets/{id} | Edit/delete budget |
| GET, POST | /goals | List/create savings goal |
| PUT, DELETE | /goals/{id} | Edit/delete goal |
| GET, POST | /recurring | List/create recurring schedules |
| PUT, DELETE | /recurring/{id} | Edit/pause/resume/delete schedule |
| POST | /recurring/process | Process due entries for signed-in user |
| GET | /dashboard | Summary, chart data, recent entries, alerts |
| GET | /analytics | Financial analysis data |
| GET | /insights | Rule-based insights |
| GET | /reports/csv | Download financial summary and transaction CSV |
| GET | /reports/pdf | Download formatted financial PDF report |

List transactions accepts `type`, `category_id`, `start`, `end`, `search`, `page`, and `page_size`. Income is represented by type=income in the normalized transaction table and uses the same CRUD endpoint. Dashboard, analytics, insights, reports accept ISO date `start` and `end`; budgets accept `month` as a date. Reports return attachments, not placeholder downloads.

### Example transaction body

```json
{
  "type": "expense",
  "category_id": 1,
  "payment_method_id": 1,
  "amount": "1250.50",
  "description": "Weekly groceries",
  "transaction_date": "2026-12-30",
  "notes": "UPI payment"
}
```
Read actual IDs from /api/reference; the example references the seeded category/payment order, not user input. Omitting category_id uses the rule-based description classifier for the selected income/expense type. A supplied valid category always overrides the suggestion. Unrecognized or ambiguous descriptions are classified as Other or Other Income. Existing Debit Card and Net Banking history can be retained when editing existing entries, but cannot be assigned to new entries or new schedules.

## Implementation phases

1. **Foundation:** React/Vite + FastAPI structure, PostgreSQL migration, reference seed, Bcrypt password hashing, JWT session authentication, profile and email-reset workflow.
2. **Income & expenses:** Parameter-bound SQLAlchemy CRUD with user isolation. Search, type, category and date filters; paginated history and income breakdown.
3. **Dashboard:** Actual SQL/Pandas summaries, responsive chart components, latest eight records, presets today/week/month/year/custom.
4. **Planning:** Monthly overall and category-wise budgets, visible threshold alerts, goal CRUD and progress indicators.
5. **Recurring:** Worker plus manual process action, daily/weekly/monthly/yearly schedule, anchor-day handling for February/leap years, account row lock and uniqueness guard to prevent duplicates.
6. **Analytics:** Decimal-based Pandas aggregates, category breakdowns, daily and month-over-month comparisons, useful rule-based insights, CSV export with spreadsheet injection mitigation and PDF export.
7. **Quality and delivery:** Pytest, PostgreSQL integration/concurrency coverage, Alembic migrations, production frontend build, containerization.

### Business logic choices

- Available balance = selected period income − selected period expenses; not a linked bank account balance.
- Total goal savings = sum of current saved amounts recorded in goals. Tracking is manual; no transfers occur and goals do not subtract from net income again.
- Savings rate = net income ÷ income × 100; zero when no income is recorded.
- Budget overview reflects the month containing the period end date; an overall budget takes precedence over category totals. Without an overall limit, the displayed total includes budgeted categories only, avoiding double-counting.
- Thresholds are live in-app warnings at >=80% and >=100%. No external push/email budget alerts are enabled.
- Six-month cash-flow chart ends in the month containing selected range end. Spending trend and donut use selected range; month-over-month compares equivalent calendar intervals when the month is partial. Average daily spend includes days with zero expense.
- Rule-based insights use transparent comparisons and a hypothetical 10% reduction of discretionary categories; they do not move money or make investment recommendations.
- Recurrence begins on chosen start date. Paused rules do not generate entries; resuming catches up missed dates from the next due date. End-of-month anchors remain stable; occurrence processing caps at 1,000 per account per invocation, with later runs continuing. Previously generated entries stay when a schedule is removed.
- All examples are opt-in and are ordinary records that can be edited or deleted.
- Currency is INR and calendar/time zone is Asia/Kolkata. No account linking, foreign-currency conversion, or actual bank/payment execution is included. In Settings, users can clear only their own financial records or delete their account; both actions require the current password and typed confirmation. Account deletion revokes all sessions using existing database foreign-key cascades. Export reports before permanent deletion.

## Local development without the complete Compose stack

Start PostgreSQL separately and create a `smartspend` database. Set environment variables in `backend/.env` (copy relevant fields from the root template; add `DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/smartspend`, `APP_URL=http://localhost:5173`, `COOKIE_SECURE=false`; configure a local SMTP inbox or real SMTP settings).

Backend, from SmartSpend/backend:
```sh
python -m venv .venv
# PowerShell: .venv\Scripts\Activate.ps1
# Bash: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python -m app.database.seed
uvicorn app.main:app --reload --port 8000
```

Worker, in a second backend terminal with the same venv:
```sh
python -m app.worker
```

Frontend, from SmartSpend/frontend:
```sh
npm ci
npm run dev
```
Visit http://localhost:5173. Vite proxies /api to port 8000. Use the same hostname specified in APP_URL.

## Testing

From backend:
```sh
python -m pytest -q
```
This uses a disposable SQLite database for fast runs. The PostgreSQL-specific concurrency test is skipped by default. For production-dialect tests, create a separate empty database **smartspend_test** (never use a production database), then:
```sh
# Bash
TEST_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/smartspend_test python -m pytest -q
# PowerShell
$env:TEST_DATABASE_URL="postgresql+psycopg://USER:PASSWORD@localhost:5432/smartspend_test"
python -m pytest -q
```
Tests create/drop test schema tables. In a separate disposable PostgreSQL database, verify migrations with `alembic upgrade head`, `alembic check` and `python -m app.database.seed`.

From frontend:
```sh
npm ci
npm run build
```
The Vite build is output to frontend/dist. This is a frontend build only: it requires the FastAPI backend to operate.

## Deployment checklist

The included Docker Compose stack is intentionally local-first; the app and Mailpit ports bind to loopback. For real internet-facing deployment:
- Set APP_URL to your exact HTTPS origin and COOKIE_SECURE=true.
- Set strong, unique DB/JWT secrets, store them in a proper secret manager, configure real SMTP with TLS, remove Mailpit from public infrastructure, monitor delivery and use a verified sender.
- Put a TLS reverse proxy in front, restrict trusted forwarding headers, configure centralized rate limiting and abuse defenses for auth, and configure security headers. The included request limiter is per-process and is not a replacement for distributed protections.
- Keep the DB and backend private; enforce least-privilege PostgreSQL roles, encryption at rest, regular backups and restore drills.
- Run the migration job before starting new API/worker versions. Use managed PostgreSQL or a protected persistent volume. Enable monitoring, structured logging, metrics, dependency auditing, and alerts.
- For scale, introduce database-side aggregates/materialized views and asynchronous report jobs, and share a central rate-limit store. Analytics scans only the current user's scoped date window, but is intentionally in-process Pandas for this version.
- Complete a security review, load test, and end-to-end browser test suite before real production use.

This is a production-oriented starter implementation, not a certified financial service. No real bank credentials, balances or accounts are connected.

### Vercel deployment

For the optional hosted personal/portfolio deployment, see [VERCEL.md](VERCEL.md). The Docker Compose development workflow remains unchanged.
