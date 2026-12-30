# Verification

- npm dependency install: succeeded.
- Vite production build: succeeded.
- SQLite integration suite: 12 passed, 1 PostgreSQL-only concurrency test skipped.
- PostgreSQL 16.16: Alembic initial migration and seed succeeded; alembic check reported no new upgrade operations.
- PostgreSQL integration suite: 13 passed, including concurrent recurring processing, per-user resource isolation, date and monetary validation, budget warning thresholds, exports, password/session revocation and reset-token reuse prevention.
- Password-reset delivery is exercised using a mocked email sender in the automated tests. The Compose configuration provides Mailpit for local manual delivery testing; configure production SMTP before real email use.

The Docker images themselves were not built or run in the development environment, which lacks Docker. The backend was tested with a real standalone PostgreSQL server. No external production hosting or live real financial records were used.

## Browser smoke check
A disposable preview combined Vite, the FastAPI service, and an isolated PostgreSQL 16.16 database. A seeded test-only session supplied sample records solely to inspect the authenticated UI; its harness is not included in this archive. Verified:
- Login screen layout, with responsive design configuration.
- Populated dashboard, income/expense chart, expense distribution, budget progress, savings rate, transaction table, and Pandas insights.
- Added an INR 199.50 expense from the transaction dialog. The backend persisted it, the latest transactions showed the new row, available balance changed from INR 41,970.00 to INR 41,770.50, expenses from INR 31,030.00 to INR 31,229.50, and the grocery budget warning changed from 88% to 90%.
- Reload preserved the saved transaction and financial totals.
- Light/dark theme toggle visibly updated the dashboard.

Full browser automation for every screen, mobile viewport QA, production load testing, SMTP deliverability, and Docker container startup remain unverified.

## Mobile and personal features

- Run `npm test` in `frontend` (Node 22+): encrypted vault round trip, incorrect passphrase, ciphertext integrity, account isolation and generation cleanup.
- Run the backend suite against a disposable PostgreSQL database named `smartspend_test`: custom-category ownership/learning, reports and budgets, card ownership, duplicate retries, concurrent sync, clear generation and account deletion.
- Test the Alembic production upgrade against a **disposable populated** database that starts at revision `6db8d5b4e9e5`; run it twice and verify the old transaction remains and `alembic check` reports no schema changes.
- In a mobile browser: register, use the bottom Add control, create a custom category in Profile, enable offline entry, return Home, disconnect, add an expense, reconnect and verify it appears exactly once. Add/update a credit card, then sign out and verify the browser vault keys are removed.
- Full offline app launch and offline login are intentionally not supported. Verify that unsynced drafts can be recovered by reopening online and unlocking with the same passphrase.
