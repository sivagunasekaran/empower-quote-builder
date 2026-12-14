# Empower Quote Builder

## Run locally on Windows

The backend needs a working database configured with `DATABASE_URL` in the
repository-root `.env` file. The database must have the migrations applied and
active quote master data and rate cards loaded.

Open two PowerShell terminals from the repository root.

### Terminal 1: API

```powershell
.\venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

The API health check is at <http://127.0.0.1:8000/health>; interactive API
documentation is at <http://127.0.0.1:8000/docs>.

### Terminal 2: frontend

```powershell
Set-Location frontend
npm install
npm run dev -- --host 127.0.0.1
```

Open <http://127.0.0.1:5173/>. Vite proxies `/api/v1` requests to the local
FastAPI server, so no separate CORS configuration is needed.

To check the frontend without the development server:

```powershell
Set-Location frontend
npm run lint
npm run build
```

The UI loads quotes, roles, employees, tiers, geographies, and business
sections from the API. Quote-line effort and billing are calculated by the
backend using the selected quote dates and rate-card year.
