"""Database-backed sessions shared by the API and the four domain services."""
from collections import deque
from os import environ
from hashlib import sha256
from secrets import token_urlsafe
from threading import Lock
from time import time

import httpx
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Account, LoginSession, SignupChallenge

import json
from app import public_demo

SUBJECTS = json.loads(environ.get("KRIYANT_SUBJECTS", "{}"))
HOSTED = environ.get("RENDER") == "true"
INTEGRATED = HOSTED or bool(SUBJECTS)
if HOSTED and not SUBJECTS:
    # The hosted demo uses the existing provisioned roster for Site 1 only.
    # Additional sites or accounts require explicit membership mappings.
    slots = {"supervisor": iter(["shift-lead-a", "shift-lead-b"]),
             "operator": iter(["meena"]), "technician": iter(["ravi"])}
    for entry in json.loads(environ.get("INITIAL_ACCOUNTS") or "[]"):
        member = next(slots.get(entry["role"], iter(())), None)
        if member:
            SUBJECTS[entry["email"].strip().lower()] = member
    if not SUBJECTS:
        raise RuntimeError("Hosted operations require an explicit subject map or initial accounts.")
LOCAL_OPEN = not INTEGRATED and environ.get("KRIYANT_LOCAL_OPEN") == "1"
PUBLIC_DEMO = INTEGRATED and (HOSTED or environ.get("PUBLIC_DEMO") == "1")
COOKIE_PATH = "/"


def subject(user):
    if public_demo.active.get():
        return "meena"
    return SUBJECTS.get((user.email or "").strip().lower(), "")
router = APIRouter(prefix="/api/auth")
hasher = PasswordHasher()
COOKIE = "kriyant_dev_session" if INTEGRATED else "kriyant_session"
LIFETIME = 8 * 3600
attempts: deque[float] = deque()
registration_attempts: deque[float] = deque()
lock = Lock()


class Login(BaseModel):
    demo_name: str = Field(default="", max_length=60)
    email: str = Field(max_length=254)
    password: SecretStr = Field(min_length=1, max_length=256)


class ChangePassword(BaseModel):
    current: SecretStr = Field(max_length=256)
    replacement: SecretStr = Field(min_length=12, max_length=256)


def check_origin(request: Request):
    origin = request.headers.get("origin")
    if origin and origin not in get_settings().cors_origin_list:
        raise HTTPException(403, "Untrusted origin.")


def digest(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def session_account(request: Request, db: Session = Depends(get_db)) -> Account:
    check_origin(request)
    if public_demo.active.get():
        return Account(email=public_demo.EMAIL, role="operator", name=public_demo.display_name(request.cookies.get(COOKIE)))
    if LOCAL_OPEN:
        if not request.client or request.client.host not in {"127.0.0.1", "::1"} or request.url.hostname not in {"localhost","127.0.0.1","::1"}:
            raise HTTPException(403, "Local workspace only.")
        return Account(name="Local workspace", role="local")
    token = request.cookies.get(COOKIE)
    user = token and db.scalar(select(Account).join(LoginSession).where(
        LoginSession.digest == digest(token), LoginSession.expires > int(time())))
    if not user:
        raise HTTPException(401, "Sign in to continue.")
    return user


def current_user(request: Request, db: Session = Depends(get_db)) -> Account:
    user = session_account(request, db)
    if public_demo.active.get():
        return user
    if INTEGRATED:
        from app.scope import bind_scope
        bind_scope(db, user, subject(user))
    return user


def supervisor(user: Account = Depends(current_user)) -> Account:
    if not LOCAL_OPEN and user.role != "supervisor":
        raise HTTPException(403, "Supervisor access required.")
    return user


def identity(user: Account) -> dict[str, str]:
    extra = {}
    if public_demo.active.get():
        extra = {"subject": "meena", "site": "site-1", "line": "L1", "preview": True}
    elif INTEGRATED and subject(user):
        from app.database import SessionLocal
        from app.scope import bind_scope
        with SessionLocal() as db:
            bind_scope(db, user, subject(user))
            extra = {"subject": subject(user), "site": db.info["scope"][2], "line": db.info["scope"][3]}
    return {**extra, "email": user.email, "name": user.name, "role": user.role}


def verify(user: Account | None, password: str):
    with lock:
        now = time()
        while attempts and attempts[0] < now - 60:
            attempts.popleft()
        if len(attempts) >= 12:
            raise HTTPException(429, "Too many attempts. Try again in a minute.")
        attempts.append(now)
    if user is None:
        hasher.hash(password)
    else:
        try:
            if hasher.verify(user.password_hash, password):
                return
        except VerifyMismatchError:
            pass
    raise HTTPException(401, "Email or password is incorrect.")


def start_session(user: Account, request: Request, response: Response, db: Session):
    token = token_urlsafe(32)
    now = int(time())
    db.execute(delete(LoginSession).where(LoginSession.expires <= now))
    db.execute(delete(LoginSession).where(LoginSession.digest == digest(request.cookies.get(COOKIE, ""))))
    db.add(LoginSession(email=user.email, digest=digest(token), expires=now + LIFETIME))
    db.commit()
    response.set_cookie(COOKIE, token, max_age=LIFETIME, httponly=True, samesite="strict",
                        secure=request.url.scheme == "https", path=COOKIE_PATH)
    response.headers["Cache-Control"] = "no-store"
    return identity(user)


class SignupEmail(BaseModel):
    email: str = Field(max_length=254)


def signup_provider() -> str | None:
    config = [environ.get("KRIYANT_GMAIL_" + key, "").strip()
              for key in ("CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN", "FROM")]
    if any(config):
        return "gmail" if all(config) and "@" in config[-1] else None
    if all(environ.get("KRIYANT_SMTP_" + key, "").strip()
           for key in ("HOST", "FROM", "USER", "PASSWORD")):
        return "smtp"
    return None


def send_signup_code(email: str, code: str):
    subject = "Verify your Kriyant email"
    text = (f"Your Kriyant verification code is:\n\n{code}\n\nIt expires in 15 minutes. "
            "If you did not request this code, you can ignore this email.")
    provider = signup_provider()
    if provider == "gmail":
        from base64 import urlsafe_b64encode
        from email.message import EmailMessage

        message = EmailMessage()
        message["From"] = environ["KRIYANT_GMAIL_FROM"].strip()
        message["To"] = email
        message["Subject"] = subject
        message.set_content(text)
        token = httpx.post("https://oauth2.googleapis.com/token", data={
            "client_id": environ["KRIYANT_GMAIL_CLIENT_ID"].strip(),
            "client_secret": environ["KRIYANT_GMAIL_CLIENT_SECRET"].strip(),
            "refresh_token": environ["KRIYANT_GMAIL_REFRESH_TOKEN"].strip(),
            "grant_type": "refresh_token",
        }, timeout=10, follow_redirects=False)
        token.raise_for_status()
        credentials = token.json()
        if not isinstance(credentials, dict) or not credentials.get("access_token"):
            raise ValueError("Mail authentication failed.")
        response = httpx.post(
            "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
            headers={"Authorization": "Bearer " + credentials["access_token"]},
            json={"raw": urlsafe_b64encode(message.as_bytes()).decode("ascii")},
            timeout=10, follow_redirects=False,
        )
        response.raise_for_status()
        result = response.json()
        if not isinstance(result, dict) or not result.get("id"):
            raise ValueError("Email delivery was not accepted.")
        return
    if provider != "smtp":
        raise ValueError("Email delivery is not configured.")

    from email.message import EmailMessage
    from smtplib import SMTP, SMTP_SSL
    from ssl import create_default_context

    message = EmailMessage()
    message["From"] = environ["KRIYANT_SMTP_FROM"]
    message["To"] = email
    message["Subject"] = subject
    message.set_content(text)
    port = int(environ.get("KRIYANT_SMTP_PORT", "465"))
    context = create_default_context()
    host = environ["KRIYANT_SMTP_HOST"]
    with (SMTP(host, port, timeout=10) if port == 587 else
          SMTP_SSL(host, port, timeout=10, context=context)) as smtp:
        if port == 587:
            smtp.starttls(context=context)
        smtp.login(environ["KRIYANT_SMTP_USER"], environ["KRIYANT_SMTP_PASSWORD"])
        smtp.send_message(message)


class Registration(Login):
    code: str = Field(default="", max_length=100)
    name: str = Field(min_length=1, max_length=80)
    password: SecretStr = Field(min_length=12, max_length=256)


@router.get("/options")
def options(request: Request):
    from app.enterprise.auth import is_local_request
    local = is_local_request(request.client.host if request.client else None, request.url.hostname)
    hosted_signup = HOSTED and environ.get("KRIYANT_SELF_SIGNUP", "1") == "1"
    hosted_signup = hosted_signup and signup_provider() is not None
    return {"email_verification": hosted_signup, "registration": hosted_signup or (local and not INTEGRATED and environ.get("KRIYANT_WORKSTATION") == "1")}


@router.post("/signup-code", dependencies=[Depends(check_origin)], status_code=202)
def signup_code(body: SignupEmail, request: Request, db: Session = Depends(get_db)):
    import re
    from smtplib import SMTPException

    if not options(request)["email_verification"]:
        raise HTTPException(403, "Email signup is unavailable.")
    email = body.email.strip().lower()
    if not re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9.-]+[.][a-z0-9]+", email):
        raise HTTPException(422, "Enter a valid email address.")
    with lock:
        now = time()
        while registration_attempts and registration_attempts[0] <= now - 60:
            registration_attempts.popleft()
        if len(registration_attempts) >= 12:
            raise HTTPException(429, "Too many signup attempts. Try again in a minute.")
        registration_attempts.append(now)
    if email in SUBJECTS or email == public_demo.EMAIL or db.get(Account, email):
        return {"accepted": True}
    code = token_urlsafe(24)
    db.execute(delete(SignupChallenge).where(SignupChallenge.expires <= int(now)))
    db.add(SignupChallenge(digest=digest(code), email=email, expires=int(now) + 900))
    db.commit()
    try:
        send_signup_code(email, code)
    except (OSError, SMTPException, ValueError, httpx.HTTPError):
        db.execute(delete(SignupChallenge).where(SignupChallenge.digest == digest(code)))
        db.commit()
        raise HTTPException(503, "Could not send a verification email. Try again shortly.") from None
    return {"accepted": True}


@router.post("/register", dependencies=[Depends(check_origin)], status_code=201)
def register(body: Registration, request: Request, response: Response, db: Session = Depends(get_db)):
    import re
    from sqlalchemy.exc import IntegrityError

    if not options(request)["registration"]:
        raise HTTPException(403, "Contact your administrator for access.")
    email = body.email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+[.][^@\s]+", email) or not body.name.strip():
        raise HTTPException(422, "Enter a name and valid email address.")
    if email == public_demo.EMAIL or email in SUBJECTS:
        raise HTTPException(409, "That address is reserved. Use a different email address.")
    if HOSTED:
        now = int(time())
        challenge = db.execute(delete(SignupChallenge).where(
            SignupChallenge.digest == digest(body.code.strip()),
            SignupChallenge.email == email,
            SignupChallenge.expires > now,
        ).returning(SignupChallenge.digest)).scalar_one_or_none()
        if challenge is None:
            raise HTTPException(422, "The verification code is invalid or expired.")
    user = Account(email=email, name=body.name.strip(), role="operator",
                   password_hash=hasher.hash(body.password.get_secret_value()))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Account already exists. Sign in instead.") from None
    return start_session(user, request, response, db)


class DemoLogin(BaseModel):
    name: str = Field(default="", max_length=60)
    invite: str = Field(default="", max_length=32)


@router.post("/demo", dependencies=[Depends(check_origin)])
def open_demo(body: DemoLogin, request: Request, response: Response):
    if not PUBLIC_DEMO:
        raise HTTPException(403, "Demo unavailable.")
    demo_name = body.name.strip() or "Demo visitor"
    identity_key = request.cookies.get(public_demo.VISITOR) or token_urlsafe(32)
    demo_token = public_demo.new_session(demo_name, identity_key, body.invite.strip())
    if demo_token is None:
        raise HTTPException(503, "All demo sandboxes are in use. Try again later.")
    for key, value, lifetime in [(COOKIE, demo_token, 3600), (public_demo.VISITOR, identity_key, 2592000)]:
        response.set_cookie(key, value, max_age=lifetime, httponly=True,
                            secure=HOSTED or request.url.scheme == "https", samesite="strict", path="/")
    response.headers["Cache-Control"] = "no-store"
    return {"name": demo_name, "email": public_demo.EMAIL, "role": "operator",
            "subject": "meena", "site": "site-1", "line": "L1", "preview": True}


@router.get("/demo-usage", dependencies=[Depends(check_origin)])
def demo_usage(request: Request):
    if not public_demo.active.get():
        raise HTTPException(403, "Demo only.")
    return public_demo.usage(request.cookies.get(COOKIE))


@router.post("/login", dependencies=[Depends(check_origin)])
def login(body: Login, request: Request, response: Response, db: Session = Depends(get_db)):
    if PUBLIC_DEMO and body.email.strip().lower() == public_demo.EMAIL:
        if body.password.get_secret_value() != public_demo.PASSWORD:
            raise HTTPException(401, "Email or password is incorrect.")
        return open_demo(DemoLogin(name=body.demo_name[:60]), request, response)
    user = db.get(Account, body.email.strip().lower())
    verify(user, body.password.get_secret_value())
    return start_session(user, request, response, db)


@router.get("/me")
def me(response: Response, user: Account = Depends(session_account)):
    response.headers["Cache-Control"] = "no-store"
    return identity(user)


@router.post("/password")
def change_password(body: ChangePassword, request: Request, response: Response,
                    user: Account = Depends(session_account), db: Session = Depends(get_db)):
    db.refresh(user, with_for_update=True)
    verify(user, body.current.get_secret_value())
    user.password_hash = hasher.hash(body.replacement.get_secret_value())
    db.execute(delete(LoginSession).where(LoginSession.email == user.email))
    return start_session(user, request, response, db)


@router.post("/logout", dependencies=[Depends(check_origin)])
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    db.execute(delete(LoginSession).where(LoginSession.digest == digest(request.cookies.get(COOKIE, ""))))
    db.commit()
    response.delete_cookie(COOKIE, path=COOKIE_PATH)
    return {"signed_out": True}
