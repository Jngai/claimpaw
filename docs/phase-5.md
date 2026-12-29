# Phase 5 — full-stack application

## What was implemented

- FastAPI endpoints for session, pets, invoices, documents, investigations, packages, and policy questions
- Local demo owner sessions with an HttpOnly cookie
- React, TypeScript, and Tailwind dashboard
- Investigation progress, reimbursement, citations, and missing-document display
- Owner approve/reject actions that never submit a claim
- API tests for authentication, isolation, investigation, and approval

Amazon Cognito is not provisioned in this phase. The dashboard uses synthetic demo owners so the app can run locally without paid AWS resources.

## How it works

1. Start the API on `127.0.0.1:8001` and the Vite dashboard on `127.0.0.1:5173`. Port 8001 is the ClaimPaw default because 8000 is commonly used by other local apps.
2. Sign in as Alex Rivera or Jordan Lee. The API stores the owner in a server-side session.
3. Every later request uses that session. A browser-supplied owner id cannot expand access.
4. Offline investigation runs the existing tool workflow and persists a review package.
5. Approval updates the package status and keeps `submitted_to_insurer` false.

## Manual verification

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".\backend[dev]"
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m uvicorn claimpaw.api.app:app --host 127.0.0.1 --port 8001
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`, sign in as Alex Rivera, investigate `INV-MAPLE-WELLNESS-001`, confirm the `$64.00` estimate, then approve the package.

Sign in as Jordan Lee and confirm Maple is not listed.

## Remaining gaps

- Cognito hosted UI and JWT validation are not implemented.
- Live Bedrock investigation is still CLI-only.
- The dashboard is a local Vite app. CloudFront/S3 hosting is planned in Phase 6 and is not applied yet.
- AgentCore Runtime is not serving this API yet.
