# Evaluation methodology

Run `python -m evaluations.runner` from the project root or use Evaluation Lab. The runner starts a disposable SQLite worker, seeds a fixed April 1, 2026 snapshot, indexes the five shipped playbooks and evaluates v1 and v2. JSON-compatible YAML stores the 30 cases. Seven categories cover structure (5), selection (5), business rules (5), factual evidence (4), retrieval (4), approval (4) and error handling (3).

Each case executes the graph and records applicable assertions, timing and provider token counts. For risk, independently specified expected scores are compared with the response. Retrieval checks whether an expected source appears in the cited passages. Approval cases inspect actual drafts and resume decisions. The model adapter returns native tool requests, and the application projects final facts from evidence. Grounding checks test declared facts and evidence references. They do not establish the correctness of arbitrary prose.

The mock planner is deterministic and does not interpret natural-language prompt versions. Identical mock rates verify the harness and application logic. To compare model behavior, configure ANTHROPIC_API_KEY and CLAUDE_MODEL and explicitly run `python -m evaluations.runner --mode live --version both`. Each run can incur provider charges. Repeat to measure variability. Configure INPUT_USD_PER_MTOK and OUTPUT_USD_PER_MTOK from your account's model-specific rates for cost estimates.

CLI reports are written under evaluations/reports. API runs also persist report metadata with the authenticated owner. The worker always uses simulation. Port the YAML structure, result aggregation and HTML renderer to ResearchGPT by replacing fixture preparation and case execution with its own retrieval pipeline.
