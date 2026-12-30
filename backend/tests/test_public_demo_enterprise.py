from fastapi.testclient import TestClient

from app import auth, public_demo
from app.main import app


def test_demo_session_opens_isolated_enterprise_workspace(monkeypatch):
    monkeypatch.setattr(auth, "PUBLIC_DEMO", True)
    monkeypatch.setattr(auth, "LOCAL_OPEN", False)
    with TestClient(app, base_url="https://testserver") as client:
        login = client.post("/api/auth/login", json={
            "email": public_demo.EMAIL, "password": public_demo.PASSWORD,
        })
        assert login.status_code == 200
        assert login.json()["preview"] is True
        assert client.get("/api/auth/me").status_code == 200
        session = client.get("/v1/enterprise/session")
        assert session.status_code == 200, session.text
        assert session.json()["org_id"] == "org-chennai-auto"
        assert client.get("/v1/enterprise/orgs").status_code == 200
        assert client.get("/v1/enterprise/session", headers={"X-Org-Id": "real-org"}).status_code == 403
        assert client.post("/v1/enterprise/orgs", json={"name": "forbidden"}).status_code == 403

        plan = client.post("/v1/enterprise/assistant/plan", json={"message": "list all machines available"})
        assert plan.status_code == 200, plan.text
        assert "Hydraulic Press 12" in plan.json()["reply"]
        url = "/v1/enterprise/simulator/control"
        asset = {"asset_id": "m-press-12"}
        assert client.post(url, json={**asset, "action": "start"}).status_code == 200
        fault = client.post(url, json={**asset, "action": "inject", "fault_type": "sustained_breach"})
        assert fault.status_code == 200, fault.text
        with TestClient(app, base_url="https://testserver") as other:
            assert other.post("/api/auth/login", json={
                "email": public_demo.EMAIL, "password": public_demo.PASSWORD,
            }).status_code == 200
            status = other.post(url, json={**asset, "action": "status"})
            assert status.json()["data"]["streaming"] is False


def test_named_preview_starter(monkeypatch):
    monkeypatch.setattr(auth, "PUBLIC_DEMO", True)
    monkeypatch.setattr(auth, "LOCAL_OPEN", False)
    with TestClient(app, base_url="https://testserver") as client:
        login = client.post("/api/auth/login", json={
            "email":public_demo.EMAIL, "password":public_demo.PASSWORD, "demo_name":"Alex"})
        assert login.json()["name"] == "Alex"
        assert client.get("/api/auth/me").json()["name"] == "Alex"
        url = "/v1/enterprise/live/"
        started = client.post(url+"starter", json={"dataset":"assembly","line":"line-ev-chassis"})
        assert started.status_code == 201, started.text
        assert len(client.get(url+"workspace").json()["assets"]) >= 4
        assert client.post("/v1/enterprise/orgs/onboard", json={}).status_code == 403
        client.post("/api/auth/logout")


def test_demo_seats_usage_and_renewal(monkeypatch):
    monkeypatch.setattr(auth, "PUBLIC_DEMO", True)
    with TestClient(app, base_url="https://testserver") as c:
        def start(code=""):
            return c.post("/api/auth/demo", json={"invite":code})

        def stats():
            return c.get("/api/auth/demo-usage").json()

        def ask():
            return c.post("/v1/enterprise/assistant/plan", json={"message":"list all machines available"}).status_code

        assert start().status_code == 200
        invite = stats()["invite"]
        assert [ask() for _ in range(4)] == [200, 200, 200, 429]
        c.post("/api/auth/logout")
        assert start().status_code == 200
        assert stats()["remaining"] == 0 and ask() == 429
        for seat in (2, 3):
            c.cookies.clear()
            assert start(invite).status_code == 200
            assert stats()["remaining"] == 3 and stats()["seats"] == seat
            assert ask() == 200
        assert stats()["org_used"] == 5
        monkeypatch.setattr(public_demo, "today", lambda: "2099-01-01")
        assert stats()["remaining"] == 3 and stats()["org_used"] == 0
        c.cookies.clear()
        assert start(invite).status_code == 409
        assert start().status_code == 200 and stats()["invite"] != invite
