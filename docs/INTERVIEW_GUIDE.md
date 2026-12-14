# Explaining SuccessPilot

**What business task does it automate?** A manager reviews customer usage, renewal dates, tickets and engagement to decide which relationship needs attention. The tool collects those records, scores the account, prepares an outreach email and records the manager's decision.

**How does the browser communicate with Python?** React sends authenticated HTTP requests through TanStack Query. FastAPI validates the payload and resolves the user's role. SQLAlchemy loads records. Updating a customer invalidates the browser cache so the dashboard recalculates its totals.

**Why separate the risk engine?** A decision rule must return the same result for the same evidence. Python applies four explicit rules and reports warnings when evidence is missing. Claude chooses tools and proposes language. The API renders the numerical assessment from tool results.

**How does multi-step tool calling work?** Claude receives tool descriptions and input schemas. A native tool-use block names a tool and supplies arguments. The registry validates those arguments, runs the service, and returns a result tagged with the call ID. Claude can then select another tool. A step budget limits cost.

**Why LangGraph?** A graph gives explicit names to transitions and persists state. Interrupt saves the thread at review. The manager's REST action updates the database, then resumes that exact thread. A second interrupt separates approval from actual execution.

**Why MCP as well as REST?** REST serves authenticated application resources and mutations. MCP exposes a small discovered catalog to trusted local clients. Both reuse Python services. An MCP transport lets another compatible client use the same tools without embedding this application.

**How does retrieval work?** Sentence Transformers maps query and chunk text into comparable vectors. FAISS ranks normalized vectors by inner product. Returning document and chunk identifiers lets the user inspect evidence. Similarity alone cannot certify policy correctness.

**What prevents unsafe execution?** The model has a draft tool. The delivery function requires an owned workflow, manager role, matching draft version and recorded human approval. A conditional database update claims execution. Simulation writes an audit event. Restricted provider execution has an allowlist and idempotency key.

**How is quality measured?** An isolated worker runs fixed cases and checks schemas, tool names, known facts, scores, citations and approval states. Two real prompt files support comparative live tests. Mock results test deterministic software behavior. No empirical retention improvement follows from these tests.

**How would you deploy it?** Build the Docker image, apply migrations against PostgreSQL, provision a manager, persist the document/index directory and use HTTPS. Monitor runtime and provider usage. Scale the synchronous runner and process-local controls before increasing concurrency.

**What would you improve first?** Observe a manager performing the review workflow, record friction, and write a regression case for the most consequential failure. Candidate engineering work includes multi-process indexing coordination, background evaluations and broader claim verification.
