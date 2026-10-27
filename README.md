# ATS Resume Scorer

Streamlit frontend + FastAPI backend that scores resumes (PDF / DOCX / TXT) with spaCy,
Sentence-Transformers and Groq, with optional Supabase login and history.

## What was fixed (v1.1)

| Problem | Fix |
|---|---|
| Analyzer imported `backend.services.ats_scorer`, but the file was named `ats_score.py` | File renamed to `ats_scorer.py` |
| Response model required `ats_score` which the route never filled in, so every finished analysis failed | Route now sets it; also passes `strengths` through |
| Skill validation re-embedded every skill x project pair (minutes on CPU) | Each text is embedded once, in one batch |
| Groq `gpt-oss` is a reasoning model; `max_tokens=1200` often returned an empty answer | Larger budget, `reasoning_effort=low`, JSON mode, configurable model/timeout |
| `python-magic` needs a native DLL on Windows | Replaced by byte-signature detection (no native dependency) |
| Empty upload crashed validation (2-tuple unpack) | Clear `400 The uploaded file is empty` |
| TXT was not supported | PDF, DOCX and TXT supported |
| `/api/v1/health` registered twice (duplicate OpenAPI operation id) | One health route |
| Supabase save ran inside the request | Runs after the response, with timeouts; failures are only logged |
| Frontend used `localhost` (IPv6 first on Windows) and a 180 s timeout vs. a 90 s backend one | `127.0.0.1`, `(10 s connect, 150 s read)` vs. backend 120 s |
| `.env` was looked up in a different folder than where it lived | Loaded from project root (and `backend/.env` as fallback) |
| `reload=True` re-loaded both models on each save | Off by default |
| Missing `return` safety / unclear errors | Stage-by-stage logging (`STAGE ...`, `STEP ...`) and sanitized error messages |

## Setup (Windows PowerShell)

```powershell
cd path\to\Resume_ATS_Score_FIXED
python -m venv venv
.\venv\Scripts\Activate.ps1
# if activation is blocked:  Set-ExecutionPolicy -Scope Process Bypass
pip install --upgrade pip
pip install -r requirements.txt
python -m spacy download en_core_web_md

Copy-Item .env.example .env
notepad .env        # paste your real GROQ_API_KEY and Supabase values
```

`weasyprint` (PDF *report* export only) needs GTK libraries on Windows. If its install or import
fails, analysis still works; only "Generate PDF Report" is unavailable.

## Run

Terminal 1 - backend (wait for `All models loaded. API is ready.`):

```powershell
.\venv\Scripts\Activate.ps1
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Terminal 2 - frontend:

```powershell
.\venv\Scripts\Activate.ps1
python -m streamlit run frontend\streamlit_app.py
```

Open http://localhost:8501.

If port 8000 is busy:

```powershell
Get-NetTCPConnection -LocalPort 8000 | Select-Object OwningProcess
Stop-Process -Id <PID> -Force
```

## Test the API

```powershell
# health
curl.exe http://127.0.0.1:8000/api/v1/health

# analysis needs a Supabase access token (sign in via Streamlit, or from your Supabase session)
$token = "<access_token>"
curl.exe -X POST http://127.0.0.1:8000/api/v1/analyze-resume `
  -H "Authorization: Bearer $token" `
  -F "resume=@C:\path\to\resume.pdf" `
  -F "job_description="
```

Automated tests (no network, Groq and embeddings are stubbed):

```powershell
python -m pytest -q tests
```

## Diagnosing a slow request

Watch the backend terminal. A request logs, in order: `Resume analysis request received` ->
`STAGE read` -> `STAGE parse` -> `Resume parsed` -> `STEP 1` (Groq) -> `STEP 2` (skill validation) ->
`STEP 3/4` (JD) -> `STEP 5/6` -> `Request finished`. The last line printed is where it stalled.
Full log: `backend\logs\ats_scorer.log`.

## Security

* Never commit `.env`. The ZIP you sent contained a real `backend\.env`; **rotate** your Groq key
  and your Supabase keys, since that file was shared.
* `SUPABASE_KEY` is the service-role key and must only be used by the backend.
