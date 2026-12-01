"""Email verification: links, tokens and the optional publishing gate.

A verification token is signed with a key derived from, but different to, the
access-token key, so neither kind of token can stand in for the other. The
gate on publishing and reserving is off unless EMAIL_VERIFICATION_REQUIRED is
set, so deployments without SMTP keep working as before.
"""
import logging
import smtplib
from urllib.parse import parse_qs, urlparse

import pytest
from pydantic import ValidationError

from app.auth.security import create_access_token, create_email_verification_token
from app.config import Settings, settings
from app.utils import email as email_utils

LISTING = {
    "title": "Wooden chair",
    "description": "A sturdy item in decent shape.",
    "category": "furniture",
    "condition": "good",
    "latitude": 43.238,
    "longitude": 76.945,
}


@pytest.fixture
def outbox(monkeypatch):
    sent = []

    def capture(to, subject, text, html_body=None):
        sent.append({"to": to, "subject": subject, "text": text, "html": html_body})

    monkeypatch.setattr(email_utils, "send_email", capture)
    monkeypatch.setattr(settings, "public_app_url", "https://qoldau.example")
    return sent


@pytest.fixture
def verification_required(monkeypatch):
    monkeypatch.setattr(settings, "email_verification_required", True)


def _register(client, email="new-user@example.com", full_name="New User"):
    resp = client.post("/auth/register", json={"email": email, "password": "password123", "full_name": full_name})
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"headers": {"Authorization": f"Bearer {token}"}, "email": email}


def _token_from(mail):
    link = next(word for word in mail["text"].split() if word.startswith("https://"))
    parsed = urlparse(link)
    assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == "https://qoldau.example/verify-email"
    return parse_qs(parsed.query)["token"][0]


def _me(client, user):
    return client.get("/auth/me", headers=user["headers"]).json()


def test_registration_sends_a_verification_link(client, outbox):
    user = _register(client)

    assert len(outbox) == 1
    assert outbox[0]["to"] == "new-user@example.com"
    assert _token_from(outbox[0])
    assert _me(client, user)["email_verified"] is False


def test_link_verifies_the_email_and_can_be_opened_twice(client, outbox):
    user = _register(client)
    token = _token_from(outbox[0])

    first = client.post("/auth/verify-email", json={"token": token})
    second = client.post("/auth/verify-email", json={"token": token})

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert _me(client, user)["email_verified"] is True


def test_garbage_token_is_rejected(client):
    resp = client.post("/auth/verify-email", json={"token": "not-a-real-token-at-all"})

    assert resp.status_code == 400
    assert resp.json()["detail"] == "Verification link is invalid or has expired"


def test_expired_token_is_rejected(client, outbox, monkeypatch):
    user_id = _me(client, _register(client))["id"]
    monkeypatch.setattr(settings, "email_verification_ttl_hours", -1)
    expired = create_email_verification_token(user_id, "new-user@example.com")

    resp = client.post("/auth/verify-email", json={"token": expired})

    assert resp.status_code == 400


def test_token_for_a_different_address_is_rejected(client, outbox):
    user_id = _me(client, _register(client))["id"]
    forged = create_email_verification_token(user_id, "someone-else@example.com")

    resp = client.post("/auth/verify-email", json={"token": forged})

    assert resp.status_code == 400


def test_access_token_cannot_verify_an_email(client, outbox):
    user_id = _me(client, _register(client))["id"]

    resp = client.post("/auth/verify-email", json={"token": create_access_token(user_id)})

    assert resp.status_code == 400


def test_verification_token_is_not_a_bearer_token(client, outbox):
    _register(client)
    token = _token_from(outbox[0])

    resp = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert resp.status_code == 401


def test_resend_sends_a_fresh_link(client, outbox):
    user = _register(client)

    resp = client.post("/auth/resend-verification", headers=user["headers"])

    assert resp.status_code == 202, resp.text
    assert len(outbox) == 2
    assert outbox[1]["to"] == "new-user@example.com"


def test_resend_refuses_when_already_verified(client, outbox):
    user = _register(client)
    client.post("/auth/verify-email", json={"token": _token_from(outbox[0])})

    resp = client.post("/auth/resend-verification", headers=user["headers"])

    assert resp.status_code == 400
    assert resp.json()["detail"] == "Email is already verified"
    assert len(outbox) == 1


def test_resend_requires_login(client):
    assert client.post("/auth/resend-verification").status_code == 401


def test_html_body_escapes_the_name(client, outbox):
    _register(client, full_name="<b>Bold</b> Name")

    assert "&lt;b&gt;Bold&lt;/b&gt;" in outbox[0]["html"]
    assert "<b>Bold</b>" not in outbox[0]["html"]


def test_me_reports_whether_verification_is_required(client, outbox, verification_required):
    user = _register(client)

    me = _me(client, user)

    assert me["email_verification_required"] is True
    assert me["email_verified"] is False


def test_unverified_user_cannot_publish_or_reserve_when_required(client, outbox, monkeypatch, make_user, make_listing):
    listing = make_listing(make_user())
    monkeypatch.setattr(settings, "email_verification_required", True)
    user = _register(client)

    create = client.post("/listings", headers=user["headers"], json=LISTING)
    reserve = client.post(f"/listings/{listing['id']}/reservations", headers=user["headers"])

    assert create.status_code == 403
    assert create.json()["detail"] == "Email address is not verified"
    assert reserve.status_code == 403


def test_verified_user_can_publish_and_reserve_when_required(client, outbox, monkeypatch, make_user, make_listing):
    listing = make_listing(make_user())
    monkeypatch.setattr(settings, "email_verification_required", True)
    user = _register(client)
    client.post("/auth/verify-email", json={"token": _token_from(outbox[-1])})

    create = client.post("/listings", headers=user["headers"], json=LISTING)
    reserve = client.post(f"/listings/{listing['id']}/reservations", headers=user["headers"])

    assert create.status_code == 201, create.text
    assert reserve.status_code == 201, reserve.text


def test_unverified_user_can_publish_when_not_required(client, outbox):
    user = _register(client)

    resp = client.post("/listings", headers=user["headers"], json=LISTING)

    assert resp.status_code == 201, resp.text


def test_unsent_email_is_logged_at_a_level_uvicorn_shows(monkeypatch, caplog):
    monkeypatch.setattr(settings, "smtp_host", "")
    caplog.set_level(logging.DEBUG, logger="app.utils.email")

    email_utils.send_email("someone@example.com", "Subject", "https://qoldau.example/verify-email?token=abc")

    records = [r for r in caplog.records if "verify-email?token=abc" in r.getMessage()]
    assert records
    assert all(r.levelno >= logging.WARNING for r in records)


SECRET = "x" * 40


def test_requiring_verification_without_smtp_fails_at_startup():
    with pytest.raises(ValidationError, match="SMTP_HOST"):
        Settings(jwt_secret_key=SECRET, email_verification_required=True, smtp_host="", _env_file=None)


def test_smtp_without_public_url_fails_at_startup():
    with pytest.raises(ValidationError, match="PUBLIC_APP_URL"):
        Settings(jwt_secret_key=SECRET, smtp_host="smtp.example.com", public_app_url="  ", _env_file=None)


def test_complete_email_settings_are_accepted():
    configured = Settings(
        jwt_secret_key=SECRET,
        smtp_host="smtp.example.com",
        public_app_url="https://qoldau.example",
        email_verification_required=True,
        _env_file=None,
    )
    assert configured.email_verification_required is True


def test_default_settings_without_email_are_accepted():
    assert Settings(jwt_secret_key=SECRET, _env_file=None).smtp_host == ""


def test_me_reports_whether_email_can_be_delivered(client, make_user, monkeypatch):
    user = make_user()
    assert client.get("/auth/me", headers=user["headers"]).json()["email_delivery_enabled"] is False

    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    assert client.get("/auth/me", headers=user["headers"]).json()["email_delivery_enabled"] is True


class FakeSMTP:
    instances: list["FakeSMTP"] = []
    reject_login = False

    def __init__(self, host, port, timeout=None, context=None):
        self.host, self.port = host, port
        self.calls: list[str] = []
        self.sent = []
        FakeSMTP.instances.append(self)

    def starttls(self, context=None):
        self.calls.append("starttls")

    def login(self, username, password):
        self.calls.append(f"login:{username}")
        if FakeSMTP.reject_login:
            raise smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted")

    def send_message(self, message):
        self.sent.append(message)

    def close(self):
        self.calls.append("close")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.calls.append("quit")
        return False


@pytest.fixture
def fake_smtp(monkeypatch):
    FakeSMTP.instances = []
    FakeSMTP.reject_login = False
    monkeypatch.setattr(email_utils.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_username", "sender@example.com")
    monkeypatch.setattr(settings, "smtp_password", "app-password")
    return FakeSMTP


def test_smtp_check_logs_in_without_sending(fake_smtp):
    result = email_utils.check_smtp()

    server = fake_smtp.instances[-1]
    assert "Logged in to smtp.example.com:587" in result
    assert server.calls == ["starttls", "login:sender@example.com", "quit"]
    assert server.sent == []


def test_smtp_check_can_send_a_test_message(fake_smtp):
    result = email_utils.check_smtp("me@example.com")

    server = fake_smtp.instances[-1]
    assert "me@example.com" in result
    assert len(server.sent) == 1
    assert server.sent[0]["To"] == "me@example.com"


def test_smtp_check_reports_a_wrong_password_and_closes_the_connection(fake_smtp):
    fake_smtp.reject_login = True

    with pytest.raises(smtplib.SMTPAuthenticationError):
        email_utils.check_smtp()

    assert fake_smtp.instances[-1].calls[-1] == "close"


def test_smtp_check_without_host_fails(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "")
    with pytest.raises(RuntimeError, match="SMTP_HOST"):
        email_utils.check_smtp()


def test_send_email_never_raises_on_a_wrong_password(fake_smtp, caplog):
    fake_smtp.reject_login = True

    email_utils.send_email("someone@example.com", "Subject", "Body")

    assert any("Failed to send email" in record.getMessage() for record in caplog.records)
