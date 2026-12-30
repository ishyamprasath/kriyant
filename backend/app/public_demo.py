"""Isolated, disposable sample workspaces for public demo sessions."""
from datetime import datetime, timezone
from hashlib import sha256

from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import DemoMember, DemoUsage
from contextvars import ContextVar
from pathlib import Path
from secrets import token_urlsafe
from time import monotonic
from tempfile import TemporaryDirectory
from threading import Lock

from sqlalchemy.pool import NullPool
from sqlalchemy.orm import sessionmaker

EMAIL = "demo@kriyant.test"
PASSWORD = "Explore-Kriyant"
active = ContextVar("public_demo", default=False)
_lock = Lock()
_stores = None
sandbox = ContextVar("demo_sandbox", default=None)
_sessions = {}
_members = {}
_workspaces = {}
_names = {}
VISITOR = "kriyant_visitor"


def display_name(token):
    with _lock:
        return _names.get(token, "Demo visitor")


def today():
    return datetime.now(timezone.utc).date().isoformat()


def take_assistant_turn(token):
    with _lock, SessionLocal.begin() as db:
        if token not in _members:
            return False
        if db.get_bind().dialect.name == "postgresql":
            from sqlalchemy.dialects.postgresql import insert
        else:
            from sqlalchemy.dialects.sqlite import insert
        stmt = insert(DemoUsage).values(visitor=_members[token], day=today(), requests=1)
        stmt = stmt.on_conflict_do_update(
            index_elements=["visitor", "day"],
            set_={"requests": DemoUsage.requests + 1, "last_used": func.now()},
            where=DemoUsage.requests < 3,
        )
        return db.execute(stmt.returning(DemoUsage.requests)).scalar_one_or_none() is not None


def usage(token):
    with _lock, SessionLocal() as db:
        visitor = _members.get(token)
        if not visitor:
            raise HTTPException(401, "Start a demo first.")
        org = db.get(DemoMember, visitor).organisation
        users = db.scalars(select(DemoMember.visitor).filter_by(organisation=org)).all()
        day = today()
        counts = dict(db.execute(select(DemoUsage.visitor, DemoUsage.requests).where(
            DemoUsage.visitor.in_(users), DemoUsage.day == day)).all())
        return {"invite": org, "seats": len(users), "day": day,
                "remaining": 3 - counts.get(visitor, 0), "org_used": sum(counts.values())}


def join(visitor, invite):
    for _ in range(3):
        try:
            with SessionLocal.begin() as db:
                existing = db.get(DemoMember, visitor)
                if existing:
                    if invite and invite != existing.organisation:
                        raise HTTPException(409, "This browser already belongs to a demo organisation.")
                    return existing.organisation
                org = invite or token_urlsafe(18)
                taken = db.scalar(select(func.count()).select_from(DemoMember).filter_by(organisation=org))
                if invite and not taken:
                    raise HTTPException(404, "Check your demo invite code.")
                if taken >= 3:
                    raise HTTPException(409, "This demo organisation already has three users.")
                db.add(DemoMember(visitor=visitor, organisation=org, seat=taken + 1))
                return org
        except IntegrityError:
            continue
    raise HTTPException(409, "Please retry joining the demo.")


def _end(key):
    _sessions.pop(key, None)
    _members.pop(key, None)
    _names.pop(key, None)


def new_session(name, identity, invite):
    with _lock:
        now = monotonic()
        visitor = sha256(identity.encode()).hexdigest()
        for key, (expires, org) in list(_sessions.items()):
            if expires <= now:
                _end(key)
        for org, (expires, _) in list(_workspaces.items()):
            if expires <= now:
                del _workspaces[org]
        if len(_sessions) >= 32 and visitor not in _members.values():
            return None
        org = join(visitor, invite)
        if org not in _workspaces and len(_workspaces) >= 32:
            return None
        for key, member in list(_members.items()):
            if member == visitor:
                _end(key)
        token = "preview-" + token_urlsafe(32)
        expires, _ = _workspaces.setdefault(org, (now + 3600, None))
        _sessions[token] = (expires, org)
        _members[token] = visitor
        _names[token] = name
        return token


def session_stores(token):
    with _lock:
        session = _sessions.get(token)
        if session is None or session[0] <= monotonic():
            return None
        expires, org = session
        resources = _workspaces[org][1]
        if resources is None:
            resources = build_stores()
            _workspaces[org] = (expires, resources)
        return resources


def end_session(token):
    with _lock:
        _end(token)


def stores():
    current = sandbox.get()
    if current is not None:
        return current
    global _stores
    with _lock:
        if _stores is None:
            _stores = build_stores()
        return _stores


def build_stores():
    from app import database, seed
    from app.v1 import store

    directory = TemporaryDirectory(prefix="kriyant-demo-")
    base = "sqlite:///" + Path(directory.name).as_posix()
    engine = database.build_engine(base + "/studio.db", poolclass=NullPool)
    database.init_db(engine)
    studio = sessionmaker(bind=engine, expire_on_commit=False)
    ledger = store.session_factory(store.bootstrap(store.create_v1_engine(base + "/ops.db", poolclass=NullPool)))
    with studio() as db:
        seed.seed_demo_data(db)
        from app.enterprise.seed import seed_enterprise_data
        seed_enterprise_data(db)
    with ledger() as db:
        store.seed_demo(db)
    return studio, ledger, directory
