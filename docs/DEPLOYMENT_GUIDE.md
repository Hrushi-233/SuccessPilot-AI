# Deployment and external services

## Local production-like environment

Configure .env using setup.ps1. Add POSTGRES_PASSWORD with a unique URL-safe random value. Install Docker Desktop, then run:

```powershell
docker compose up --build -d
docker compose exec backend python -m scripts.seed_database
docker compose exec backend python -m scripts.create_user manager
docker compose exec backend python -m backend.app.rag
```

Visit http://localhost:5173. PostgreSQL holds customer records and LangGraph checkpoints. The workspace volume holds uploaded documents, the embedding model and FAISS data. Back up both stores together. The backend image also serves the production SPA at port 8000. Keep a single backend worker for the local rate limiter and filesystem index lock.

## Render

Push the reviewed repository to your own remote, then create a Blueprint from render.yaml. Review the currently available database, disk and instance plans and associated charges before applying it. The template provisions PostgreSQL, an HTTPS web service and a persistent disk. The image runs migrations on startup. In the authenticated service shell, run the three Python initialization commands shown above without the Docker Compose prefix. Set CORS_ORIGINS to your deployed HTTPS origin. Rotate credentials via the service environment. Check /api/health, sign in and complete a simulated approval journey.

Embedding dependencies, model loading and in-process evaluation workers require sufficient memory and storage. Benchmark the chosen instance. Hosting, persistent storage and live provider usage can all incur charges. No public deployment or production load test is implied.

## Claude

Set AI_MODE=live, ANTHROPIC_API_KEY and an available CLAUDE_MODEL ID. Restart the backend. The application uses the Anthropic Messages API directly with native tool schemas, a bounded tool budget, request timeouts and one provider retry. Leave secrets on the backend. Mock mode requires no provider account.

## Restricted email

Leave EMAIL_MODE=simulated for local demos. For an explicitly authorized real test, configure EMAIL_MODE=resend, RESEND_API_KEY, a verified RESEND_FROM sender, RESEND_TEST_RECIPIENT and comma-separated RESEND_ALLOWED_RECIPIENTS. Restart the service, inspect the draft, approve its version and execute explicitly. The destination is the configured test mailbox. The provider idempotency key combines thread and version. Sent records indicate provider acceptance. Confirm final delivery directly with the provider. A timeout leaves an uncertain outcome for manual reconciliation.

## Security and operational limits

Use TLS, restrict database and disk access, back up checkpoints and uploaded data, and protect interactive administration. Browser tokens expire after 30 minutes and stay in memory. Role and ownership checks operate server-side. Documents and customer content are untrusted evidence. Login and expensive requests have process-local limits. Use upstream request-body limits and a shared rate limiter before scaling. Uploaded documents are for trusted manager use. There is no malware scanner, cross-tenant isolation, SSO or independent security audit.
See the [Render Blueprint specification](https://render.com/docs/blueprint-spec) for current plan identifiers and persistent disk settings.
