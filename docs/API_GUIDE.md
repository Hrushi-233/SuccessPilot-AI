# REST API

Open /docs for request bodies, response codes and validation constraints. All application routes use /api. Use the returned bearer token in the Authorization header. Login accepts name and password. The application requires a locally provisioned user and a signing secret.

| Routes | Access and behavior |
|---|---|
| POST /login, GET /health | Sign in, check service readiness |
| GET /me, POST /logout | Inspect session or invalidate it |
| GET /customers, /customers/{id} | Read accounts. List supports q, offset and limit. Manager details include contact email. |
| POST /customers, PUT /customers/{id}, POST /import | Manager create, edit or atomic CSV import |
| GET /dashboard, /renewals, /risk | Portfolio distribution, trends, exposure, renewal horizon and ranked risks |
| POST /risk/{id}, GET /risk/{id} | Save a deterministic assessment or retrieve saved history |
| POST /agent, GET /agent/{thread} | Run a request, inspect owned response and tool timeline |
| GET /approvals, /approvals/{id} | Manager-owned drafts and decision history |
| PUT /approvals/{id} | Submit revised subject, body and current version |
| POST /approvals/{id}/{approve,reject,execute} | Separate version-bound operations with role and ownership checks |
| GET /kb, /kb/search | Index status, documents and semantic retrieval |
| POST /kb/upload, /kb/index | Manager-only upload and indexing |
| POST /evaluations, GET /evaluations | Run isolated evaluation and retrieve results |
| GET /evaluations/{id}/{html,json} | Export owned report |
| GET /activity, POST /feedback, GET /feedback | Role-scoped events, feedback intake and manager feedback review |

Managers can POST /api/customers/{cid}/activity with kind engagement (day, note), usage (day, events, active_users), or ticket (title). Usage readings are corrected by saving the same date. PUT /api/customers/{cid}/tickets/{ticket_id}/resolve closes the specified account ticket. Both routes record an audit event for changes.
