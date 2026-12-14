import os
import re
from time import perf_counter
from anthropic import Anthropic
from pydantic import BaseModel, Field, ConfigDict
from .config import ROOT
from .tools import REGISTRY


class Response(BaseModel):
    request_type: str
    summary: str
    customer_references: list[int] = Field(default_factory=list)
    risk_assessment: list[dict] = Field(default_factory=list)
    supporting_evidence: list[dict] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    playbook_citations: list[dict] = Field(default_factory=list)
    proposed_actions: list[dict] = Field(default_factory=list)
    approval_status: str = "Not required"
    missing_information: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class EvidenceSelection(BaseModel):
    """The model selects measured evidence. Server-owned facts render the answer."""

    model_config = ConfigDict(extra="forbid", strict=True)
    primary_index: int = Field(
        ge=0, le=7, description="Zero-based index of the most relevant tool result"
    )
    citation_indices: list[int] = Field(
        default_factory=list,
        max_length=3,
        description="Indices of relevant search_playbook results",
    )


def pick_mock(question, evidence):
    q = question.lower()
    if not evidence:
        if "high risk" in q or "high-risk" in q:
            return "list_high_risk_customers", {}
        if "renewals" in q:
            return "get_upcoming_renewals", {}
        if "policy" in q or "playbook" in q:
            return "search_playbook", {"query": question[:400]}
        return "list_customers", {}
    first = evidence[0]
    if first["name"] != "list_customers" or (
        len(evidence) > 1 and evidence[-1]["name"] != "search_playbook"
    ):
        return None
    accounts = first["result"]
    ids = re.findall(r"(?:customer\s*#?|account\s*#?|#)(\d+)\b", q)
    matches = [c for c in accounts if c["name"].lower() in q or str(c["id"]) in ids]
    if len(matches) != 1:
        return None
    for token, name in [
        ("outreach", "draft_outreach"),
        ("email", "draft_outreach"),
        ("draft", "draft_outreach"),
        ("ticket", "get_support_tickets"),
        ("usage", "get_usage_metrics"),
        ("report", "generate_customer_success_report"),
        ("risk", "calculate_customer_risk"),
    ]:
        if token in q:
            if name == "draft_outreach" and len(evidence) == 1:
                return "search_playbook", {
                    "query": "Personalized customer outreach guidelines and next steps"
                }
            return name, {"customer_id": matches[0]["id"]}
    return "get_customer", {"customer_id": matches[0]["id"]}


def select_live(messages, version):
    client = Anthropic(timeout=25, max_retries=1)
    tools = [
        dict(name=n, description=d, input_schema=m.model_json_schema())
        for n, (m, d) in REGISTRY.items()
    ]
    tools.append(
        dict(
            name="present_evidence",
            description="Finish the response by selecting verified tool results in call order. "
            "Use only indices that were returned for this request.",
            input_schema=EvidenceSelection.model_json_schema(),
        )
    )
    start = perf_counter()
    result = client.messages.create(
        model=os.environ["CLAUDE_MODEL"],
        max_tokens=max(128, min(2048, int(os.getenv("MAX_OUTPUT_TOKENS", "800")))),
        system=(ROOT / "evaluations" / "prompts" / f"{version}.txt").read_text(
            encoding="utf8"
        ),
        messages=messages,
        tools=tools,
        tool_choice={"type": "auto", "disable_parallel_tool_use": True},
    )
    block = next((b for b in result.content if b.type == "tool_use"), None)
    usage = dict(
        input_tokens=result.usage.input_tokens,
        output_tokens=result.usage.output_tokens,
        latency_ms=round(1000 * (perf_counter() - start)),
    )
    return (
        block.model_dump(include={"id", "name", "type", "input"}) if block else None
    ), usage


def response_from(evidence, question, selection=None):
    if not evidence:
        return Response(
            request_type="clarification",
            summary="Please specify a customer or portfolio question.",
        )
    last = evidence[selection["primary_index"]] if selection else evidence[-1]
    name, data = last["name"], last["result"]
    output = Response(request_type=name, summary="", supporting_evidence=[last])
    if isinstance(data, dict) and "error" in data:
        output.summary = data["error"]
        output.warnings.append(data["error"])
    elif name in (
        "list_customers",
        "list_high_risk_customers",
        "get_upcoming_renewals",
    ):
        output.customer_references = [r["id"] for r in data]
        output.summary = f"{len(data)} matching accounts."
        if name == "list_customers" and any(
            k in question.lower()
            for k in ("risk", "outreach", "email", "usage", "ticket")
        ):
            output.summary = "Please specify one exact company name or customer #ID."
            output.missing_information.append("Customer selection")
    elif name == "search_playbook":
        output.playbook_citations = data
        output.summary = f"{len(data)} relevant playbook passages retrieved."
        output.recommendations = [r["text"] for r in data]
    elif name == "draft_outreach":
        output.summary = "Outreach draft prepared for review."
        output.proposed_actions = [data]
        output.customer_references = [data["customer_id"]]
        output.approval_status = "Pending Approval"
    else:
        cid = last["args"].get("customer_id")
        output.customer_references = [cid] if cid else []
        output.summary = name.replace("_", " ").capitalize() + f" for customer #{cid}."
        risk = (
            data
            if name == "calculate_customer_risk"
            else data.get("risk")
            if isinstance(data, dict)
            else None
        )
        if risk:
            output.risk_assessment = [risk]
            output.summary = (
                f"Customer #{cid} scores {risk['score']}/100 · {risk['category']}."
            )
            output.missing_information = risk["warnings"]
    citations = (
        [evidence[i] for i in selection["citation_indices"]]
        if selection
        else evidence[:-1]
    )
    for e in citations:
        if e["name"] == "search_playbook" and isinstance(e["result"], list):
            output.playbook_citations.extend(e["result"])
            output.recommendations.extend(r["text"] for r in e["result"])
    return output
