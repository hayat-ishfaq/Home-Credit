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
Access tokens are passed to the typed API client by callers and are not stored
in browser storage.
