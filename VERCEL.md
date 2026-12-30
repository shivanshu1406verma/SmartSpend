# Deploy SmartSpend on Vercel (personal / portfolio project)

The repository is configured as one Vercel project using Vercel Services (Beta):
Vite/React serves web pages, FastAPI serves `/api/*` on the same domain. This
preserves HTTP-only session cookies and origin checks. This configuration does
not replace or change the local Docker Compose setup.

## 1. Create the cloud database and initialize it

1. Sign up at https://neon.com/ and create a **new** Free PostgreSQL project,
   e.g. `smartspend`. Select a region close to your Vercel backend region.
2. In the Neon console click **Connect**. Copy the connection string (not the
   entire `psql` command). For the one-time migration, disable pooling if
   offered. Use the pooled URL for the deployed app.
3. On the Windows machine with your working local Docker project, run:

   ```powershell
   cd C:\Users\KIIT\Downloads\SmartSpend
   $dbUrl = Read-Host "Paste the NEW Neon database connection string"
   $dbUrl = $dbUrl -replace '^postgres(ql)?://','postgresql+psycopg://'
   docker compose run --rm --no-deps -e "DATABASE_URL=$dbUrl" migrate
   Remove-Variable dbUrl
   ```

   Only proceed when the migration succeeds. This initializes the cloud
   database (schema and reference categories/payment methods). It does not copy
   or delete your local financial records. Make sure the connection string is
   for the intended new cloud database. Do not paste credentials into chat, a
   Git commit, or the frontend. Use a fresh database, not your test database.
   For the current update the production Vercel backend build also runs Alembic automatically (see §5).

## 2. Import the repository

1. Go to https://vercel.com/new and sign in with GitHub. Choose **Hobby** for
   personal/non-commercial use; don't select a paid plan.
2. Import `shivanshu1406verma/SmartSpend`, branch `main`.
3. Leave the root directory at the repository root (`./`), **not**
   `frontend` or `backend`. Use the checked-in `vercel.json`; no custom
   install/build/output overrides are needed. Vercel Services currently uses a
   beta configuration and must be supported on your project.

## 3. Configure production environment variables

Add these in the import screen or in **Settings → Environment Variables**.
Select Production only; do not grant preview builds access to the live database.

| Name | Value |
|---|---|
| DATABASE_URL | Pooled Neon connection string from Connect; `postgresql://...` is accepted |
| JWT_SECRET | A fresh random secret of at least 32 characters (never reuse a public example) |
| CRON_SECRET | A different fresh random secret of at least 16 characters |
| COOKIE_SECURE | `true` |
| TIMEZONE | `Asia/Kolkata` |
| APP_URL | Optional if Vercel system environment variables are enabled; otherwise the exact public HTTPS origin |
| BREVO_API_KEY | Optional: Brevo transactional email API key |
| MAIL_FROM | Optional: Brevo-approved sender, e.g. `SmartSpend <your-verified-email>` |

On Windows PowerShell, generate each secret separately:

```powershell
([guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N"))
```

Enable **System Environment Variables** so the backend knows it is running on
Vercel and can use `VERCEL_PROJECT_PRODUCTION_URL` for its canonical HTTPS
origin. Set APP_URL explicitly if you use a custom domain or the canonical
origin differs from the one you actually open. Don't include a path or trailing
slash. Redeploy after changing any variable.

## 4. Deploy and test

Click **Deploy**. Once it completes, open the production domain displayed by
Vercel (not the generated preview/deployment URL).

* `/api/health` should return `{"status":"ok"}`.
* `/api/docs` should show Swagger.
* Register a fresh account, add income and an expense, refresh the dashboard,
  edit/delete a transaction, and download a report. Open a second account and
  check that records are isolated.
* In Vercel Schedules/Cron Jobs, confirm `/api/cron/recurring` runs once a
  day at around 05:30–06:29 India time on Hobby. In-app manual processing
  remains available and duplicate protection remains in the database.
* For forgot-password email: create a Brevo account, configure an approved
  sender/domain and API key, add the two email variables above, and redeploy.
  Test delivery against an address you control. Mailpit is local-only; without
  a configured email provider, password reset delivery does not work.

## 5. Upgrading existing SmartSpend deployments

The repository's backend service now runs `python build.py` during deployment. Production builds require the existing DATABASE_URL and Vercel system environment variables, acquire a PostgreSQL transaction advisory lock, and run `alembic upgrade head`. Preview/development builds do not change production data. The new revision adds card tracking, private categories, sync receipts, and an account data-generation field; it leaves existing income and expense records intact. A failed migration fails the deployment. Keep a verified database backup before a production schema upgrade.

Check **Deployments → Build Logs** for **SmartSpend database schema is ready.** after a Git push. Then check the production site. If a hosted build fails, do not reset the database. Inspect the build error. An old application release cannot fully interpret custom categories, so roll back by fixing forward or restoring a verified pre-upgrade backup rather than running a destructive downgrade.

If needed, after updating your local source and building the migrate image, run the same PowerShell migration command from §1 using your **existing** Neon connection string. Never share credentials. Vercel automatically skips already-applied migrations.

## Free tier and limitations

Vercel Hobby is for personal/non-commercial use, with function usage limits and
daily legacy cron scheduling. Neon Free has storage/compute limits and may
sleep when idle. Brevo's optional Free tier has email quotas and sender approval
requirements. Check current provider terms and quotas; do not enable automatic
paid upgrades. Vercel Services is Beta; actual hosted build and end-to-end
behavior must be verified on your account. Auth request throttling is currently
per process; use shared/distributed rate limiting, monitoring, backups and an
email delivery/retry strategy before putting real financial data into a public
production service. Large reports and large recurring backlogs may hit function
time or response-size limits.

Official references:
- https://vercel.com/docs/services
- https://vercel.com/docs/plans/hobby
- https://vercel.com/docs/schedules/cron-jobs/manage-cron-jobs
- https://neon.com/docs/introduction/plans
- https://developers.brevo.com/docs/send-a-transactional-email
