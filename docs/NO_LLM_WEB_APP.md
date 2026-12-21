# No-LLM Web App (Prompt 8B)

Chosen option: **8B hosted web app** (smallest real option for this stack; FastAPI already serves the static Next export).

## What runs
- Backend API: FastAPI (`src.main:app`) serves `/api/*` and also serves the built frontend.
- Frontend: Next.js static export in `frontend/out`, served by FastAPI at `/app/*` (chat UI remains at `/`).

## Build
```powershell
cd frontend
npm ci
npm run build
```

## Run locally (hosted-style single server)
```powershell
cd trinity-ai-system
$env:TRINITY_ENV='production'   # optional
C:\Users\rudra\AppData\Local\Programs\Python\Python312\python.exe -m uvicorn src.main:app --host 0.0.0.0 --port 8000
```

Then open:
- Guided create (no LLM): `http://localhost:8000/app/create`
- Workspace: `http://localhost:8000/app/`
- Chat (experimental): `http://localhost:8000/`

## Notes
- No LLM/model calls required for the guided create flow.
- Native `Trinity.exe` is optional; when missing, native-only actions are disabled with a clear reason and Python fallback engines remain where available.
- Demo pricing/fab data remains labeled as DEMO DATA.
