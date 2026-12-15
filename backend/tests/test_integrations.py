from unittest.mock import Mock
from backend.app import actions


def test_csv_transaction_and_validation(client, headers):
    h = headers()
    body = b"name,industry,contact,csm,plan,value,renewal\nTest Orbit,Tech,csm@example.invalid,Lin,Growth,14000,2026-05-02\n"
    assert client.post(
        "/api/import", headers=h, files={"file": ("example.csv", body)}
    ).json() == {"imported": 1}
    r = client.get("/api/customers?q=Test%20Orbit", headers=h).json()[0]
    assert "Usage comparison unavailable" in r["risk"]["warnings"]
    assert (
        client.post(
            "/api/import", headers=h, files={"file": ("example.csv", body)}
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/import",
            headers=h,
            files={"file": ("example.csv", body.replace(b"2026-05-02", b"bad"))},
        ).status_code
        == 400
    )
    assert (
        client.get("/api/customers?q=Test%20Orbit", headers=h).json()[0]["id"]
        == r["id"]
    )


def test_restricted_resend_mock(client, headers, monkeypatch):
    h = headers()
    client.post(
        "/api/agent",
        headers=h,
        json={"question": "Draft outreach for Neelkamal Gridworks"},
    )
    draft = client.get("/api/approvals", headers=h).json()[0]
    path = f"/api/approvals/{draft['id']}/"
    assert client.post(path + "approve", headers=h, json={"version": 1}).is_success
    for k, v in dict(
        EMAIL_MODE="resend",
        RESEND_API_KEY="fixture",
        RESEND_FROM="verified@company.test",
        RESEND_TEST_RECIPIENT="test@company.test",
        RESEND_ALLOWED_RECIPIENTS="test@company.test",
    ).items():
        monkeypatch.setenv(k, v)
    send = Mock(return_value=Mock(json=lambda: {"id": "provider-fixture"}))
    monkeypatch.setattr(actions.httpx, "post", send)
    result = client.post(path + "execute", headers=h, json={"version": 1}).json()
    assert result["state"] == "Sent" and result["provider_id"] == "provider-fixture"
    assert send.call_args.kwargs["json"]["to"] == ["test@company.test"]
    assert send.call_args.kwargs["headers"]["Idempotency-Key"].endswith("-1")
    client.post(path + "execute", headers=h, json={"version": 1})
    send.assert_called_once()


def test_agent_via_real_mcp(client, headers):
    result = client.post(
        "/api/agent",
        headers=headers("reader"),
        json={"question": "List high-risk customers", "mcp": True},
    ).json()
    assert result["result"]["customer_references"]
    assert any(t["details"].get("transport") == "MCP stdio" for t in result["traces"])


def test_rag_index_and_citations(client, headers, monkeypatch, tmp_path):
    import numpy as np
    from backend.app import rag

    # A fixed encoder isolates index persistence and metadata mapping from model downloads.
    class Encoder:
        def encode(self, texts, normalize_embeddings):
            return np.asarray(
                [[1.0, 0.0] if "escalat" in t.lower() else [0.0, 1.0] for t in texts],
                dtype="float32",
            )

    monkeypatch.setattr(rag, "encoder", lambda: Encoder())
    monkeypatch.setattr(rag, "INDEX", tmp_path / "index")
    assert rag.build()["chunks"] >= 5
    assert rag.search("escalate support tickets")[0]["title"] == "Support escalation"
    assert rag.build()["status"] == "Ready"
    assert (
        client.post(
            "/api/kb/upload",
            headers=headers("reader"),
            files={"file": ("brief.txt", b"Sample")},
        ).status_code
        == 403
    )


def test_evaluation_report():
    from evaluations.runner import render_html

    html = render_html(
        {
            "mode": "mock",
            "dataset_version": "test",
            "versions": [
                {
                    "version": "v1",
                    "passed": 0,
                    "cases": [
                        {
                            "id": "grounding",
                            "passed": False,
                            "reason": "missing evidence",
                            "latency_ms": 5,
                        }
                    ],
                }
            ],
        }
    )
    assert "missing evidence" in html and "0/1" in html


def test_log_redaction():
    from backend.app.monitoring import redact

    text = redact("token Bearer abcdef contact demo@example.invalid password=sensitive")
    assert "abcdef" not in text and "demo@" not in text and "sensitive" not in text


def test_portfolio_batches_related_records(client):
    from sqlalchemy import event
    from backend.app.db import Session, engine
    from backend.app.services import portfolio

    statements = []

    def track(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    with engine.connect() as connection, Session(bind=connection) as db:
        event.listen(connection, "before_cursor_execute", track)
        accounts = portfolio(db, synthetic=True)
        assert len(accounts) == 24
        assert len(statements) == 5
        assert all(
            len(c["usage"]) >= 6 and c["tickets"] and c["interactions"]
            for c in accounts
        )
