# SuccessPilot AI

**Agentic Customer Success Copilot with MCP Integration and Automated LLM Evaluation**

Identify customer risks. Automate decisions. Improve customer retention.

SuccessPilot gives SaaS customer success managers a portfolio view, evidence-backed account reviews and a controlled path from a risk signal to a reviewed email. The initial workspace contains 24 fictional Indian companies with fictional Indian customer success managers and annual contract values in INR. Portfolio totals and contract exposure come from the database.

## Run on Windows

Use PowerShell from the repository root with Node 22+, npm and Python 3.12 or uv installed. Initial setup downloads the dependencies. The index command downloads the public MiniLM embedding model on its first run.

```powershell
.\scripts\setup.ps1
.\.venv\Scripts\python.exe -m scripts.create_user manager
.\.venv\Scripts\python.exe -m backend.app.rag
.\scripts\run_local.ps1
```

Open [the workspace](http://localhost:5173) and sign in with the password you chose at the prompt. Interactive API documentation is at [FastAPI docs](http://127.0.0.1:8000/docs). The script stops the API when the frontend process ends. The environment file holds a randomly generated signing secret. Use a separate account for a viewer with `python -m scripts.create_user analyst --role viewer`.

## Working with customer activity

Open a customer profile as a manager. Under **Record account activity**, log a dated conversation, enter product events and active users for a reporting period, or open a support ticket. Use **Resolve** beside an open ticket when the issue is closed. Use comparable reporting periods for usage. Correct a reading by saving the same date again. Each save updates the account evidence, portfolio ranking and audit trail. Account activity can be entered manually for newly created or imported accounts.

## Demonstration

1. Open Overview and inspect the health distribution and exposure. Open Risk Center, select Neelkamal Gridworks and review its score breakdown.
2. Ask the copilot “List high-risk customers”. Expand the evidence table and execution timeline. Enable local MCP tools and repeat to observe the stdio transport in tool traces.
3. Ask “Draft outreach for Neelkamal Gridworks”. Open the pending draft, edit it and approve the displayed version. An edit after approval requires another review.
4. Click **Execute approved draft** and confirm. In the default configuration the result is **Simulated Delivery**. Open Activity Logs to see the approval and execution events.
5. Search the Knowledge Base for “How should I escalate open tickets?” and inspect the source chunk. Run the deterministic suite in Evaluation Lab and export its results.
6. Submit feedback from Settings after trying the workflow.

## Architecture

```mermaid
flowchart LR
    UI[React + TypeScript] --> API[FastAPI + JWT]
    API --> S[Shared customer services]
    API --> G[LangGraph]
    G --> L[Claude native tool selection or explicit mock]
    L --> T[Validated tool registry]
    T --> S
    G --> M[MCP client]
    M -->|stdio discovery and call| P[FastMCP server]
    P --> T
    S --> DB[(SQLite or PostgreSQL)]
    T --> F[MiniLM + FAISS]
    G --> H[Versioned approval and execution gates]
    H --> E[Simulation or restricted Resend]
```

React Router manages navigation. TanStack Query fetches server state and invalidates it after changes. Tailwind, a local shadcn-style Button built with Radix and CVA, Lucide and Recharts provide interface components. FastAPI uses Pydantic for boundary validation and SQLAlchemy/Alembic for relational storage. Pandas parses imports. Anthropic's SDK exposes native tool calls directly. LangGraph checkpoints use the database backend configured for the deployment.

## Project map

| Component | Responsibility |
|---|---|
| `backend/app/risk.py` | Pure date, usage, ticket and engagement rules. The score is computed in Python. |
| `backend/app/services.py`, `tools.py` | Load customer evidence and validate tool arguments for multiple callers. |
| `backend/app/llm.py`, `graph.py` | Select tools, collect evidence, project structured responses, pause and resume. |
| `backend/app/actions.py` | Check ownership, draft version and human decision. Record simulated or provider-accepted actions. |
| `backend/app/rag.py` | Extract text, chunk it, persist normalized embeddings in FAISS, return cited passages. |
| `mcp_server/` | Expose six local read tools and exercise real discovery via the client. |
| `evaluations/` | Run YAML cases against an isolated data snapshot and export measured reports. |
| `frontend/src/` | Login, portfolio analytics, account details, copilot, approvals, retrieval, evaluations and feedback. |

## Data and security

Customer IDs connect contracts, usage, tickets, interactions and saved risk assessments. Workflow thread IDs connect owners, checkpoints, traces and drafts. Approvals are unique per draft/version. Roles are checked at API boundaries and again before delivery. Separate tables persist audit events, evaluation results and user feedback.

The browser restores the original 30-minute session after reload through an HttpOnly, SameSite=Strict cookie scoped to the session endpoint. Use HTTPS outside localhost. Logout invalidates previously issued session tokens for the account. The HTTP API emits correlation IDs and logs method and status. Tool events store timing and status. Checkpoints and drafts contain business data and require restricted database access and backups.

Managers can open **Settings & feedback → Invite a viewer**, choose an unused account name and generate an invitation. Share the name and code privately with the intended teammate. They select **Join with an invitation** on the sign-in screen and choose a password. Anyone holding the code can claim that name until it is taken or the code expires after 24 hours. Generating a second code does not revoke the first. All viewers share the same portfolio, so only invite trusted teammates.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
.\.venv\Scripts\python.exe -m evaluations.runner
.\.venv\Scripts\python.exe -m mcp_server.client_demo
cd frontend
npm.cmd run lint
npm.cmd test
npm.cmd run build
npm.cmd run e2e
```

The browser suite starts disposable local services. On machines without Edge install Chromium using `npx playwright install chromium`. See [project status](PROJECT_STATUS.md) for observed outcomes and remaining validation.

## Operating guides

- [Architecture and database](docs/ARCHITECTURE.md)
- [Graph diagram, nodes and conditional routing](docs/AGENT_WORKFLOW.md)
- [REST API and permissions](docs/API_GUIDE.md)
- [MCP client, Inspector and trust boundary](docs/MCP_GUIDE.md)
- [Evaluation methodology and limitations](docs/EVALUATION_GUIDE.md)
- [Docker, Render, Claude and Resend configuration](docs/DEPLOYMENT_GUIDE.md)
- [Interview questions and trade-offs](docs/INTERVIEW_GUIDE.md)
- [Representative-user validation worksheet](docs/USER_FEEDBACK.md)

Future improvements include asynchronous job workers for larger portfolios, delivery webhook reconciliation, SSO, shared rate limiting, broader grounded-language evaluation and independent security review.
