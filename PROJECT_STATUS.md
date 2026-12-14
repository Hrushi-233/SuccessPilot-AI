# SuccessPilot AI project status

## Current phase

The local portfolio demonstration is implemented. Phase 9, live provider and user validation, is pending. A production rollout has not been verified.

## Implemented and exercised

- Migrated SQLite, seeded 24 fictional accounts and computed account health and dashboard metrics from stored data.
- Implemented JWT sessions, manager/viewer permissions, customer editing, CSV import and feedback storage.
- Built the React workspace, a ten-tool registry, a Claude native tool adapter and an explicitly labeled mock planner.
- Ran persistent LangGraph workflows, including version-bound review, rejection, explicit execution, simulated delivery and audit history.
- Verified PostgreSQL migration and resumption of a paused approval in a fresh Python process.
- Indexed five playbooks with MiniLM and FAISS. Exercised real MCP discovery and tool invocation via local stdio.
- Implemented the evaluation lab, HTML/JSON report export, Dockerfiles, Compose, CI configuration and a Render Blueprint.

## Verification evidence

| Check | Observed outcome |
|---|---|
| Backend suite | 15 passed together, plus the additional log-redaction test passed separately |
| Frontend unit tests | 3 passed |
| Playwright | 2 passed, covering the desktop approval journey and mobile navigation and feedback |
| Frontend lint, TypeScript and production build | Passed |
| Deterministic evaluations | v1 30/30 and v2 30/30 on the same synthetic snapshot |
| Live Claude evaluations | No measured results |
| Packaged application | SPA and health endpoint returned HTTP 200 in the local startup check |

## Decisions, remaining validation and limits

Risk is calculated by Python rules. Claude selects tools. Human decisions and delivery authorization are enforced in the database-backed service. The default email mode simulates delivery. Resend adapter tests used a mock provider.

Live Claude requires an Anthropic key and model ID. A real Resend test requires a key, verified sender and explicitly allowlisted test recipient. Docker deployment, hosted CI, public deployment, security review and representative-user feedback remain unverified. The small fixed evaluation dataset cannot establish real customer retention impact.

See README.md for local setup and the demonstration, docs/DEPLOYMENT_GUIDE.md for deployment, and evaluations/reports/mock.html for the case results.

