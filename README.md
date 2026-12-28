# amex
Monthly spend analysis, with optional expense splitting in a household.

| Directory | What |
|---|---|
| `core/` | `spending_core`: framework-free domain logic (Amex parsing, categorization, settlement). Shared by everything below. |
| `backend/` | FastAPI + SQLAlchemy API, Alembic migrations |
| `frontend/` | Vite + React + TypeScript UI |
| `docs/ROADMAP.md` | The plan from PoC to a multi-household product |

## Setup (Python)
Python 3.11+. One virtualenv at the repo root covers the core and backend.

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ./core -r backend/requirements-dev.txt   # run from the repo root
```

## Tests
```bash
pytest core
cd backend && pytest
cd frontend && npm run typecheck
```

## Auth (Supabase)
Create a project at supabase.com (EU region), then:
- `backend/.env`: `SUPABASE_URL` (see `backend/.env.example`)
- `frontend/.env.local`: `VITE_SUPABASE_URL` and `VITE_SUPABASE_KEY` (the publishable/anon key)
- In Supabase, Authentication → URL Configuration: add `http://localhost:5173` as a redirect URL

Sign-in is by magic link to your email.

## Run
Backend (see `backend/README.md` for Postgres):
```bash
cd backend
alembic upgrade head
fastapi dev app/main.py              # http://localhost:8000, docs at /docs
```

Frontend:
```bash
cd frontend
npm install
npm run dev                          # http://localhost:5173
```

## Deploy (Vercel, invite only)
One Vercel project with two [services](https://vercel.com/docs/services) (`vercel.json`), with Supabase for
sign-in and Postgres:

| Service | Folder | Public path |
|---|---|---|
| `frontend` | `frontend/` (Vite) | everything else |
| `backend` | repo root, entry `api/index.py` (FastAPI) | `/api/*` |

The backend is rooted at the repo root because it needs `backend/` and `core/`. The browser calls it on the
same domain, so neither service needs a binding to the other.

**1. Close sign-ups in Supabase** (Authentication):
- Sign In / Providers: turn off "Allow new users to sign up"; keep "Confirm email" on.
- URL Configuration: set the Site URL to your Vercel URL and add it as a redirect URL.

**2. Create the tables.** Take the "Transaction pooler" connection string from Supabase's Connect dialog
(URL-encode special characters in the password), then from `backend/`, in PowerShell:
```powershell
$env:DATABASE_URL = "postgresql://..."
alembic upgrade head
Remove-Item Env:DATABASE_URL
```
This also turns on row level security, so the publishable key can't read the tables through Supabase's
Data API. Run it again after each new migration, before deploying.

**3. Import the repo in Vercel** and set these environment variables:

| Variable | Value |
|---|---|
| `DATABASE_URL` | the connection string from step 2 |
| `SUPABASE_URL` | `https://<project-ref>.supabase.co` |
| `SUPABASE_JWT_SECRET` | only if the project still uses the legacy shared secret |
| `ALLOWED_EMAILS` | your email; comma-separated for more. Empty lets nobody in |
| `VITE_SUPABASE_URL` | same as `SUPABASE_URL` |
| `VITE_SUPABASE_KEY` | the publishable key |

Leave `VITE_API_URL` unset. Set the function region (Settings, Functions) near your database.

**Adding someone:** add their email to `ALLOWED_EMAILS`, redeploy, and invite them under Supabase's
Authentication, Users. **Removing someone:** take the email off the list and redeploy.
