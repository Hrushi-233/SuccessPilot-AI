def test_real_account_activity_drives_risk(client, headers):
    manager = headers()
    viewer = headers("reader")
    profile = dict(
        name="Activity fixture",
        industry="Technology",
        contact="test@example.invalid",
        csm="Alex",
        plan="Growth",
        value=50000,
        renewal="2026-12-01",
    )
    cid = client.post("/api/customers", json=profile, headers=manager).json()["id"]
    account = f"/api/customers/{cid}"

    def record(data, auth=manager):
        return client.post(account + "/activity", json=data, headers=auth)

    def details():
        return client.get(account, headers=viewer).json()

    assert (
        record({"kind": "ticket", "title": "Export delayed"}, viewer).status_code == 403
    )
    assert (
        record(
            {"kind": "engagement", "day": "2027-01-01", "note": "Future contact"}
        ).status_code
        == 422
    )
    assert record(
        {"kind": "engagement", "day": "2026-03-01", "note": "Renewal review"}
    ).is_success
    for day, events in [("2026-02-28", 100), ("2026-03-31", 80), ("2026-03-31", 60)]:
        assert record(
            {"kind": "usage", "day": day, "events": events, "active_users": 8}
        ).is_success
    for title in ["Export", "Permissions", "Billing"]:
        assert record({"kind": "ticket", "title": title}).is_success
    c = details()
    assert len(c["usage"]) == 2 and c["risk"]["score"] == 70
    assert cid in [r["id"] for r in client.get("/api/risk", headers=manager).json()]
    ticket = c["tickets"][0]["id"]
    assert (
        client.put(
            f"/api/customers/1/tickets/{ticket}/resolve", headers=manager
        ).status_code
        == 404
    )
    for _ in range(2):
        assert client.put(
            f"{account}/tickets/{ticket}/resolve", headers=manager
        ).is_success
    assert record(
        {"kind": "engagement", "day": "2026-04-01", "note": "Agreed next steps"}
    ).is_success
    assert details()["risk"]["score"] == 35
    assert cid not in [r["id"] for r in client.get("/api/risk", headers=manager).json()]
    events = client.get("/api/activity", headers=manager).json()
    assert (
        sum(
            e["event"] == f"Ticket #{ticket} resolved for account #{cid}"
            for e in events
        )
        == 1
    )
