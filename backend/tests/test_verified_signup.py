from uuid import uuid4
import json
from base64 import urlsafe_b64decode
from email import message_from_bytes


def mail(request):
    return message_from_bytes(urlsafe_b64decode(json.loads(request.content)["raw"]))


import httpx
import pytest

from fastapi.testclient import TestClient

from app import auth
from app.main import app


@pytest.fixture(autouse=True)
def isolated_mail(monkeypatch):
    for key in ("KRIYANT_GMAIL_CLIENT_SECRET", "KRIYANT_GMAIL_REFRESH_TOKEN", "KRIYANT_GMAIL_CLIENT_ID", "KRIYANT_GMAIL_FROM", "KRIYANT_SELF_SIGNUP",
                "KRIYANT_SMTP_HOST", "KRIYANT_SMTP_FROM", "KRIYANT_SMTP_USER", "KRIYANT_SMTP_PASSWORD"):
        monkeypatch.delenv(key, raising=False)


@pytest.mark.parametrize("provider", ["smtp", "gmail"])
def test_hosted_signup_requires_emailed_code(monkeypatch, provider):
    monkeypatch.setattr(auth, "HOSTED", True)
    for name in ("HOST", "FROM", "USER", "PASSWORD"):
        monkeypatch.setenv("KRIYANT_SMTP_" + name, "configured")
    monkeypatch.delenv("KRIYANT_SELF_SIGNUP", raising=False)
    monkeypatch.setenv("RENDER", "true")
    delivered = {}
    if provider == "smtp":
        monkeypatch.setattr(auth, "send_signup_code", delivered.__setitem__)
    else:
        monkeypatch.setenv("KRIYANT_GMAIL_CLIENT_ID", "test-key")
        monkeypatch.setenv("KRIYANT_GMAIL_FROM", "Kriyant <hello@example.org>")

        monkeypatch.setenv("KRIYANT_GMAIL_CLIENT_SECRET", "secret")
        monkeypatch.setenv("KRIYANT_GMAIL_REFRESH_TOKEN", "refresh")

        def send(request):
            if request.url.host == "oauth2.googleapis.com":
                assert b"refresh_token=refresh" in request.content
                return httpx.Response(200, json={"access_token":"test-key"})
            assert str(request.url) == "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
            assert request.headers["authorization"] == "Bearer test-key"
            payload = mail(request)
            assert payload["from"] == "Kriyant <hello@example.org>"
            assert payload["to"] == email
            delivered[email] = payload.get_payload().splitlines()[2]
            return httpx.Response(200, json={"id": "sent"})

        monkeypatch.setattr(httpx, "post", httpx.Client(transport=httpx.MockTransport(send)).post)
    email = f"new-{uuid4().hex}@example.com"
    credentials = {"email": email, "password": "long-test-password"}
    account = {**credentials, "name": "New visitor"}
    with TestClient(app, base_url="https://testserver") as client:
        assert client.get("/api/auth/options").json()["email_verification"]
        assert client.post("/api/auth/signup-code", json={"email": email}).status_code == 202
        assert client.post("/api/auth/register", json=account).status_code == 422
        assert client.post("/api/auth/login", json=credentials).status_code == 401
        verified = {**account, "code": delivered[email]}
        assert client.post("/api/auth/register", json=verified).status_code == 201
        assert client.post("/api/auth/register", json=verified).status_code == 422
        assert client.post("/api/auth/logout").status_code == 200
        assert client.post("/api/auth/login", json=credentials).status_code == 200
        created = client.post("/v1/enterprise/orgs/onboard", json={
            "organisation":{"name":"Jio", "industry":"manufacturing"},
            "factory":{"name":"B","lines":["Z"]}, "starter":"food"})
        assert created.status_code == 201, created.text
        headers = {"X-Org-Id":created.json()["org_id"]}
        session = client.get("/v1/enterprise/session", headers=headers).json()
        assert session["role"] == "org_admin" and session["org_name"] == "Jio"
        assert "connectors:manage" in session["permissions"]
        assert len(client.get("/v1/enterprise/live/workspace", headers=headers).json()["assets"]) == 5


def test_signup_requires_configured_mail(monkeypatch):
    monkeypatch.setattr(auth, "HOSTED", True)
    monkeypatch.delenv("KRIYANT_SMTP_PASSWORD", raising=False)
    with TestClient(app, base_url="https://testserver") as client:
        assert not client.get("/api/auth/options").json()["registration"]
        assert client.post("/api/auth/signup-code", json={"email":"no@example.org"}).status_code == 403

def test_gmail_configuration_and_failure(monkeypatch):
    monkeypatch.setattr(auth, "HOSTED", True)
    monkeypatch.setenv("KRIYANT_GMAIL_CLIENT_ID", "test-key")
    with TestClient(app, base_url="https://testserver") as client:
        assert not client.get("/api/auth/options").json()["registration"]
        monkeypatch.setenv("KRIYANT_GMAIL_FROM", "Test <onboarding@gmail.dev>")
        assert not client.get("/api/auth/options").json()["registration"]
        monkeypatch.setenv("KRIYANT_GMAIL_CLIENT_SECRET", "secret")
        monkeypatch.setenv("KRIYANT_GMAIL_REFRESH_TOKEN", "refresh")
        monkeypatch.setenv("KRIYANT_GMAIL_FROM", "hello@example.org")
        monkeypatch.setenv("KRIYANT_SELF_SIGNUP", "0")
        assert not client.get("/api/auth/options").json()["registration"]
        monkeypatch.setenv("KRIYANT_SELF_SIGNUP", "1")
        captured = []

        def reject(request):
            if request.url.host == "oauth2.googleapis.com":
                return httpx.Response(200, json={"access_token":"test-key"})
            captured.append(mail(request).get_payload().splitlines()[2])
            return httpx.Response(403, json={"message": "sender rejected"})

        monkeypatch.setattr(httpx, "post", httpx.Client(transport=httpx.MockTransport(reject)).post)
        email = f"failed-{uuid4().hex}@example.org"
        result = client.post("/api/auth/signup-code", json={"email": email})
        assert result.status_code == 503 and "sender rejected" not in result.text
        assert client.post("/api/auth/register", json={
            "name": "Visitor", "email": email, "password": "long-test-password",
            "code": captured[0],
        }).status_code == 422
