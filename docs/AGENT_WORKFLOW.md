# Stateful workflow

```mermaid
flowchart TD
  Start --> process --> reason
  reason -->|tool selected| tools --> evidence_collection
  evidence_collection -->|read result| reason
  evidence_collection -->|draft proposed| validate
  reason -->|finished or tool budget reached| validate
  reason -->|provider error| fail --> End
  validate -->|read only| finish --> End
  validate -->|draft| prepare --> review
  review -->|rejected| finish
  review -->|approved| confirm --> execute --> finish
```

**process** initializes the request and empty evidence set. **reason** asks the active model for one next tool. The mock planner uses deterministic matching. The live planner passes JSON schemas to Claude and reads a native tool-use block. **tools** validates arguments, checks draft permissions and calls the registry or a discovered MCP tool. **evidence_collection** returns tool results to Claude with the matching call ID. The loop has an eight-call budget.

**validate** assembles a Pydantic response from the actual evidence. The server supplies customer references, risk and evidence cards. **prepare** inserts one draft per workflow and a pending version record. **review** interrupts and, on resumption, reads the stored decision. **confirm** adds a second interrupt for explicit execution. **execute** checks the database again before performing an action. **finish** projects the final status. **fail** returns a safe provider error. Traces contain node and tool events without private reasoning.

Each request gets an opaque unique thread ID. The API authenticates the owner before returning state or accepting review actions. Checkpoints survive process restarts. Drafts expire after seven days. Database conditional updates prevent a stale browser tab from executing a revised draft. A failed or uncertain external send requires operator reconciliation.
