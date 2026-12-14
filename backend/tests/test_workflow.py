import asyncio
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from pydantic import ValidationError
from backend.app import llm
from backend.app.tools import execute, MCP_READ
from mcp_server.client_demo import call


def test_portfolio(client, headers):
    assert client.get("/api/customers").status_code == 401
    h = headers("reader")
    assert client.get("/api/dashboard", headers=h).json()["synthetic"] == 24
    assert client.get("/api/customers/1", headers=h).json()["risk"]["score"] == 100
    assert client.get("/api/approvals", headers=h).status_code == 403
    assert client.post("/api/logout", headers=h).is_success
    assert client.get("/api/me", headers=h).status_code == 401


def test_review_resume(client, headers):
    h = headers()
    result = client.post(
        "/api/agent", headers=h, json={"question": "Draft outreach for Neelkamal Gridworks"}
    ).json()
    assert result["status"] == "Pending Approval"
    other = headers("other")
    assert (
        client.get("/api/agent/" + result["thread"], headers=other).status_code == 404
    )
    draft = client.get("/api/approvals", headers=h).json()[0]
    base = "/api/approvals/" + str(draft["id"])

    def act(action, version=1):
        return client.post(base + "/" + action, headers=h, json={"version": version})

    assert (
        client.post(base + "/approve", headers=other, json={"version": 1}).status_code
        == 400
    )
    assert act("execute").status_code == 400
    assert act("approve").json()["state"] == "Approved"
    assert client.put(
        base,
        headers=h,
        json={"subject": "Revised", "body": "Plan a check-in", "version": 1},
    ).is_success
    assert act("execute").status_code == 400
    assert act("approve", 2).is_success
    assert act("execute", 2).json()["state"] == "Simulated Delivery"
    assert act("execute", 2).json()["state"] == "Simulated Delivery"
    events = client.get("/api/activity", headers=h).json()
    assert (
        sum(
            a["event"] == "Simulated delivery recorded"
            and a["thread"] == result["thread"]
            for a in events
        )
        == 1
    )


def test_reject(client, headers):
    h = headers()
    result = client.post(
        "/api/agent", headers=h, json={"question": "Draft email for customer #1"}
    ).json()
    assert result["status"] == "Pending Approval"
    d = client.get("/api/approvals", headers=h).json()[0]
    url = f"/api/approvals/{d['id']}/"
    assert (
        client.post(url + "reject", headers=h, json={"version": 1}).json()["state"]
        == "Rejected"
    )
    assert (
        client.post(url + "execute", headers=h, json={"version": 1}).status_code == 400
    )


def test_schema_and_claude_adapter(monkeypatch):
    with pytest.raises(ValidationError):
        execute("calculate_customer_risk", {"customer_id": 0})
    with pytest.raises(ValidationError):
        llm.Response.model_validate({"summary": "no request type"})
    provider = Mock()
    provider.messages.create.return_value = SimpleNamespace(
        content=[], usage=SimpleNamespace(input_tokens=12, output_tokens=3)
    )
    monkeypatch.setattr(llm, "Anthropic", lambda **kwargs: provider)
    monkeypatch.setenv("CLAUDE_MODEL", "test-model")
    block, usage = llm.select_live([{"role": "user", "content": "Renewals?"}], "v1")
    assert not block and usage["input_tokens"] == 12
    assert len(provider.messages.create.call_args.kwargs["tools"]) == 11


def test_mcp(client):
    names, result = asyncio.run(call("calculate_customer_risk", {"customer_id": 1}))
    assert set(names) == set(MCP_READ) and result["score"] == 100
    with pytest.raises((ValueError, ExceptionGroup)):
        asyncio.run(call("get_customer", {"customer_id": -1}))


def test_readonly(client, headers):
    result = client.post(
        "/api/agent",
        headers=headers("reader"),
        json={"question": "List high-risk customers"},
    ).json()
    assert result["status"] == "Completed"
    assert result["result"]["customer_references"][0] == 1


def test_live_native_response_projection(client, headers, monkeypatch):
    from backend.app import graph

    calls = iter(
        [
            {
                "type": "tool_use",
                "id": "lookup",
                "name": "calculate_customer_risk",
                "input": {"customer_id": 1},
            },
            {
                "type": "tool_use",
                "id": "bad",
                "name": "present_evidence",
                "input": {"primary_index": 7},
            },
            {
                "type": "tool_use",
                "id": "answer",
                "name": "present_evidence",
                "input": {"primary_index": 0},
            },
        ]
    )

    def provider(messages, version):
        assert version == "v2"
        if len(messages) > 1:
            assert messages[-1]["content"][0]["type"] == "tool_result"
        return next(calls), {"input_tokens": 10, "output_tokens": 2, "latency_ms": 1}

    monkeypatch.setenv("AI_MODE", "live")
    monkeypatch.setattr(graph, "select_live", provider)
    result = client.post(
        "/api/agent", headers=headers(), json={"question": "Risk for customer #1"}
    ).json()
    assert result["status"] == "Completed"
    assert result["result"]["risk_assessment"][0]["score"] == 100
    assert sum(t["name"] == "Claude" for t in result["traces"]) == 3


def test_numeric_draft_guard(client):
    with pytest.raises(ValueError, match="numeric claim"):
        execute(
            "draft_outreach",
            {
                "customer_id": 1,
                "subject": "Review",
                "body": "There were 987654321 tickets.",
            },
        )
