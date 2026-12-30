import logging
import os
from asyncio import to_thread
from collections import deque
from contextlib import asynccontextmanager
from threading import Event, Lock, Thread
from time import monotonic

from app import auth, public_demo
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.dependencies import get_sarvam_client as get_sarvam_client
from app.provision import bootstrap_accounts
from app.routes import agent, experience, machine, process, workspace
from app.seed import seed_demo_data
from app.v1.errors import V1Error, v1_error_response
from app.v1.routes_access_shifts import router as v1_access_shifts_router
from app.v1.routes_handovers import router as v1_handovers_router
from app.v1.routes_incidents import router as v1_incidents_router
from app.enterprise import enterprise_router
from app.enterprise.production import router as production_router
from app.enterprise.walkthrough import router as walkthrough_router
from app.enterprise.demo_scenario import advance_scenarios, router as demo_scenario_router
from app.enterprise.live import router as live_router, run_live
from app.enterprise.seed import seed_enterprise_data
from app.enterprise.terminal import router as enterprise_terminal_router
from app.v1.store import init_v1
from app.worker import run_worker_loop

def run_operations(stop: Event):
    from worker.outbox import process_available
    from worker.ops_jobs import run_once as process_ingestion
    factory = init_v1()
    while not stop.is_set():
        try:
            with factory() as ledger:
                process_available(ledger)
            with factory() as ledger:
                process_ingestion(ledger)
        except Exception:
            logging.exception("Operations outbox poll failed")
        stop.wait(2)


def demo_scenario_enabled():
    default = "1" if os.getenv("RENDER_EXTERNAL_HOSTNAME") == "kriyant-dev-api.onrender.com" else "0"
    return os.getenv("KRIYANT_DEMO_SCENARIO", default) == "1"

def run_demo_scenarios(stop: Event):
    while not stop.wait(2):
        try:
            advance_scenarios()
        except Exception:
            logging.exception("Demo scenario tick failed")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    init_v1()
    with SessionLocal() as db:
        if os.environ.get("KRIYANT_SEED_DEMO") == "1":
            seed_enterprise_data(db)
        if not auth.LOCAL_OPEN:
            if os.getenv('KRIYANT_WORKSTATION') != '1':
                seed_demo_data(db)
            bootstrap_accounts(db)
    stop = Event()
    loops = [run_live]
    if demo_scenario_enabled():
        loops.append(run_demo_scenarios)
    if get_settings().embedded_worker:
        loops.append(run_worker_loop)
    if get_settings().embedded_worker and auth.INTEGRATED:
        from worker.excursion import _apply_sample
        from worker.outbox import process_available
        loops.append(run_operations)
    workers = [Thread(target=loop, args=(stop,), daemon=True) for loop in loops]
    for worker in workers:
        worker.start()
    try:
        yield
    finally:
        stop.set()
        for worker in workers:
            await to_thread(worker.join, 5)


settings = get_settings()
app = FastAPI(
    title="Kriyant — Voice-Programmable Factory Memory API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

live_ai_paths = frozenset({
    "/api/voice/transcribe-audio", "/api/voice/speak", "/api/rules/draft",
    "/api/agent/instructions", "/api/handovers", "/v1/enterprise/assistant/plan",
})
live_ai_requests: deque[float] = deque()
live_ai_lock = Lock()


@app.middleware("http")
async def limit_live_ai_requests(request: Request, call_next):
    path = request.url.path.rstrip("/")
    live_request = path in live_ai_paths or (path.startswith("/api/twins/") and path.endswith("/translate"))
    is_demo = request.cookies.get(auth.COOKIE, "").startswith("preview-")
    if is_demo and request.method == "POST" and ((settings.has_live_sarvam_key and live_request)
                                     or path in {"/v1/enterprise/assistant/plan", "/v1/enterprise/assistant/listen", "/v1/enterprise/assistant/speak"}
                                     or (path.startswith("/v1/enterprise/twins/experience/") and path.endswith("/translate"))
                                     or path.startswith("/v1/enterprise/walkthrough/")):
        now = monotonic()
        with live_ai_lock:
            while live_ai_requests and now - live_ai_requests[0] >= 3600:
                live_ai_requests.popleft()
            if len(live_ai_requests) >= 60:
                return JSONResponse({"detail": "The shared demo has reached its hourly voice and AI limit."}, status_code=429)
            live_ai_requests.append(now)
    cookie = request.cookies.get(auth.COOKIE, "")
    if auth.PUBLIC_DEMO and cookie.startswith("preview-") and path not in {"/api/auth/login", "/api/auth/demo"}:
        if path == "/api/auth/logout" and request.method == "POST":
            try:
                auth.check_origin(request)
            except HTTPException as exc:
                return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
            public_demo.end_session(cookie)
            response = JSONResponse({"signed_out": True})
            response.delete_cookie(auth.COOKIE, path="/")
            return response
        allowed = {
            "/v1/enterprise/live/starter",
            "/v1/enterprise/assistant/plan", "/v1/enterprise/assistant/listen",
            "/v1/enterprise/assistant/speak", "/v1/enterprise/simulator/control",
            "/v1/enterprise/twins/synthesize", "/v1/enterprise/twins/materialize",
            "/v1/enterprise/twins/experience", "/v1/enterprise/assistant/lessons",
        }
        if request.method not in {"GET", "HEAD", "OPTIONS"} and (
            request.method != "POST" or request.url.path not in allowed
        ):
            return JSONResponse({"detail": "This action is unavailable in the demo sandbox."}, status_code=403)
        from starlette.concurrency import run_in_threadpool
        resources = await run_in_threadpool(public_demo.session_stores, cookie)
        if resources is None:
            return JSONResponse({"detail": "Demo session expired. Open a new sandbox."}, status_code=401)
        if request.method == "POST" and path == "/v1/enterprise/assistant/plan":
            try:
                auth.check_origin(request)
            except HTTPException as exc:
                return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
            if not await run_in_threadpool(public_demo.take_assistant_turn, cookie):
                return JSONResponse({"detail": "All 3 demo requests used. Resets at midnight UTC."}, status_code=429)
        token = public_demo.active.set(True)
        sandbox_token = public_demo.sandbox.set(resources)
        try:
            response = await call_next(request)
            response.headers["Cache-Control"] = "private, no-store"
            return response
        finally:
            public_demo.sandbox.reset(sandbox_token)
            public_demo.active.reset(token)
    return await call_next(request)

async def handle_v1_error(request: Request, exc: V1Error):
    return v1_error_response(request, exc)


async def handle_validation_error(request: Request, exc: RequestValidationError):
    if request.url.path.startswith("/v1") and not request.url.path.startswith("/v1/enterprise"):
        return v1_error_response(request, V1Error(422, "invalid", "Invalid fields."))
    return await request_validation_exception_handler(request, exc)


def register_v1(target: FastAPI):
    target.add_exception_handler(V1Error, handle_v1_error)
    target.add_exception_handler(RequestValidationError, handle_validation_error)
    target.include_router(v1_access_shifts_router)
    target.include_router(v1_incidents_router)
    target.include_router(v1_handovers_router)


register_v1(app)
app.include_router(enterprise_router)
app.include_router(walkthrough_router)
app.include_router(production_router)
if demo_scenario_enabled():
    from app.enterprise.remote import router as remote_router
    app.include_router(remote_router)
    app.include_router(demo_scenario_router)
app.include_router(live_router)
app.include_router(enterprise_terminal_router)
if not auth.LOCAL_OPEN:
    app.include_router(auth.router)
app.include_router(workspace.router)
for domain in (agent, machine, experience, *(() if auth.INTEGRATED else (process,))):
    app.include_router(domain.router, dependencies=[Depends(auth.current_user)])
