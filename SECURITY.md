# Security and repository hygiene

## Secrets

- Never commit `.env` files, database files, private keys, API secrets or real
  account credentials.
- Copy `.env.example` for local configuration and replace placeholders locally.
- `AUTH_JWT_SECRET` must contain at least 32 random characters.
- `POSTGRES_PASSWORD` must be unique in each deployed environment.
- Production refresh cookies require `AUTH_COOKIE_SECURE=true`.
- API keys are returned once and stored only as SHA-256 hashes.

## Repository data

- Raw competition data belongs in `data/`, which is ignored by Git.
- Generated databases, SQLite files and virtual environments are ignored.
- Private keys and common certificate/key extensions are ignored.
- Applicant feature values must not be placed in screenshots, test fixtures or
  audit-log details.

## Reporting issues

Do not open a public issue with a secret, access token or private credential.
Rotate the credential first and report the affected repository privately.
