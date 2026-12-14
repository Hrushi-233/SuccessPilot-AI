# Architecture decisions

The application keeps a single customer service layer and a single agent. The UI calls the API. The graph and the MCP subprocess invoke the same registry. Database access is parameterized by SQLAlchemy. The initial Alembic revision records the table definitions independently from later ORM changes.

## Risk rules

| Evidence | Points |
|---|---:|
| Renewal in 0–30 days inclusive | 30 |
| Latest observed event count declined by more than 30% from the preceding observation | 35 |
| At least three unresolved tickets | 20 |
| Last engagement at least 14 days ago | 15 |

Scores below 30 are Healthy, scores from 30 through 59 are Needs Attention and scores of 60 or more are High Risk. These are configurable demonstration rules without scientific validation as a churn prediction model. Missing engagement, expired contracts and zero baselines generate warnings. Dates are validated before insertion. A repeat seed preserves existing records. Set REFERENCE_DATE before the first seed for reproducible dates.

## Storage

Users own workflows, feedback and evaluations. Customers have one subscription and many dated observations, interactions, tickets and risk snapshots. Workflows own trace events and at most one draft. Drafts have a version counter and approval history. Audit rows include actors, workflow IDs and request correlation IDs when invoked through HTTP.

## Retrieval

Uploads accept bounded text and PDF files with generated local filenames. Word windows overlap by 30 words. MiniLM produces normalized vectors and FAISS inner product measures cosine similarity. The content fingerprint includes source files and model identity. JSON stores titles, chunk IDs and text. Only the application writes trusted binary index files. Three passages above the configured code threshold are returned. Documents can contain misleading text. Tool permissions and final delivery checks remain server controlled.

## Trade-offs

Portfolio assembly favors readable service reuse. Per-account queries and synchronous inference suit a small demonstration. Larger tenants would need batched analytics, tenant isolation, a queue and a retention policy for checkpoints. The deployment supports one organization per instance. Roles manage access within it.
