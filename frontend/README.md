# Frontend

React, TypeScript, and Tailwind dashboard for ClaimPaw. Local development still uses the Vite proxy. After an approved Phase 6 deploy, the production build is served from S3 and CloudFront on the same origin as `/api`.

```powershell
npm install
npm run dev
```

The Vite dev server proxies `/api` to `http://127.0.0.1:8001`. Start the FastAPI app first.

Local demo sessions stand in for Cognito. Sign in as a synthetic owner; the API authorizes every record from that session.
