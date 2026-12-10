# CreditLens frontend

This is the Next.js App Router application for the CreditLens research
demonstrator.

## Local development

```powershell
npm ci
npm run dev
```

The development server is available at <http://localhost:3000>. If the backend
is not available at `http://localhost:8000`, set
`NEXT_PUBLIC_API_BASE_URL` in `.env.local` to its base URL.

Run `npm run lint` and `npm run build` before submitting frontend changes.
Sign in using the account created by the backend bootstrap. Access tokens stay
in React memory; the HttpOnly refresh cookie restores a session after reload.
For local HTTP development, set `AUTH_COOKIE_SECURE=false` in the backend
environment and allow the frontend's exact origin using
`CORS_ALLOWED_ORIGINS`. The default CORS list includes `localhost:3000` and
`127.0.0.1:3000`; use explicit trusted origins in deployment.
The model-information page is available to authenticated account roles; the
fairness dashboard is limited to Admins and Risk Managers and displays
descriptive aggregate rates, not pass/fail fairness decisions.
The repository-level [README](../README.md) contains the complete API, database,
authentication, Docker and screenshot setup.
