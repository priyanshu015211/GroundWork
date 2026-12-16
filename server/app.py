"""FastAPI boundary: session-scoped history, bounded jobs, and a built React app."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from groundwork.config import Settings
from groundwork.demo import list_examples, load_example
from groundwork.engine import run_research
from server.exports import export_run
from server.integrity_lab import audit_run
from server.claim_challenge import MAX_CLAIMS, preview_challenge
from server.challenge_service import ChallengeService, ChallengeCapacityError
from server.middleware import BodyLimitMiddleware
from server.service import CapacityError, RunService, TERMINAL
from server.store import RunStore

ROOT = Path(__file__).resolve().parents[1]
COOKIE = "groundwork_session"
VERSION = "1.0.0"


@dataclass
class ServerConfig:
    data_dir: Path = field(default_factory=lambda: ROOT / ".groundwork")
    frontend_dir: Path = field(default_factory=lambda: ROOT / "frontend" / "dist")
    owner_token: str = ""
    allow_live: bool = False
    secure_cookie: bool = False
    allowed_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173")
    max_workers: int = 2
    max_active: int = 4
    max_history: int = 50
    max_total: int = 1000
    runs_per_minute: int = 10

    @classmethod
    def from_env(cls) -> "ServerConfig":
        token = os.getenv("GROUNDWORK_OWNER_TOKEN", "").strip()
        if token and len(token) < 16:
            raise ValueError("GROUNDWORK_OWNER_TOKEN must contain at least 16 characters.")
        origins = tuple(
            value.strip().rstrip("/") for value in
            os.getenv("GROUNDWORK_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
            if value.strip()
        )
        if "*" in origins:
            raise ValueError("Use explicit GROUNDWORK_ALLOWED_ORIGINS, not a wildcard.")
        return cls(
            data_dir=Path(os.getenv("GROUNDWORK_DATA_DIR", str(ROOT / ".groundwork"))),
            owner_token=token,
            allow_live=os.getenv("GROUNDWORK_ALLOW_LIVE", "false").lower() in {"true", "1", "yes"},
            secure_cookie=os.getenv("GROUNDWORK_SECURE_COOKIE", "false").lower() in {"true", "1", "yes"},
            allowed_origins=origins,
        )


class StartResearch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    topic: str = Field(default="", max_length=500)
    mode: Literal["demo", "live"] = "demo"
    provider: Literal["demo", "gemini", "anthropic"] = "demo"
    example_id: str | None = Field(default=None, max_length=100)
    max_rounds: int = Field(default=2, ge=1, le=3, strict=True)
    max_sources: int = Field(default=8, ge=3, le=12, strict=True)

    @field_validator("topic")
    @classmethod
    def clean_topic(cls, value: str) -> str:
        return value.strip()


class StartClaimChallenge(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: Literal["gemini", "anthropic"]
    max_claims: int = Field(default=MAX_CLAIMS, ge=1, le=MAX_CLAIMS, strict=True)


class RateLimiter:
    def __init__(self, limit: int):
        self.limit = limit
        self._buckets: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def accept(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            if len(self._buckets) > 2000:
                self._buckets = defaultdict(deque, {
                    k: v for k, v in self._buckets.items() if v and v[-1] > now - 60
                })
            bucket = self._buckets[key]
            while bucket and bucket[0] <= now - 60:
                bucket.popleft()
            if len(bucket) >= self.limit:
                return False
            bucket.append(now)
            return True


def create_app(
    *, settings: Settings | None = None, config: ServerConfig | None = None,
    engine: Callable = run_research, challenge_runner: Callable | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env(require_api_keys=False)
    config = config or ServerConfig.from_env()
    limiter = RateLimiter(config.runs_per_minute)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        store = RunStore(config.data_dir / "groundwork.sqlite3")
        store.recover_interrupted()
        store.recover_interrupted_challenges()
        app.state.store = store
        app.state.service = RunService(
            store, settings, engine=engine, max_workers=config.max_workers,
            max_active=config.max_active, max_history=config.max_history,
            max_total=config.max_total,
        )
        app.state.challenge_service = ChallengeService(
            store, settings, **({"runner": challenge_runner} if challenge_runner else {}),
        )
        yield
        app.state.challenge_service.close()
        app.state.service.close()

    app = FastAPI(
        title="GroundWork API", version=VERSION,
        description="Evidence-linked research with explicit demo and live modes.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware, allow_origins=list(config.allowed_origins),
        allow_credentials=True, allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-GroundWork-Token"],
    )
    app.add_middleware(BodyLimitMiddleware, max_bytes=16_384)

    @app.middleware("http")
    async def session_and_headers(request: Request, call_next):
        if request.method in {"POST", "DELETE", "PUT", "PATCH"}:
            origin = request.headers.get("origin", "").rstrip("/")
            expected = str(request.base_url).rstrip("/")
            if origin and origin not in set(config.allowed_origins) | {expected}:
                return JSONResponse({"detail": "This request origin is not allowed."}, status_code=403)
            length = request.headers.get("content-length")
            if length:
                try:
                    if int(length) > 16_384:
                        return JSONResponse({"detail": "Request is too large."}, status_code=413)
                except ValueError:
                    return JSONResponse({"detail": "Invalid content length."}, status_code=400)
        token = request.cookies.get(COOKIE, "")
        new_cookie = not re.fullmatch(r"[A-Za-z0-9_-]{43}", token)
        if new_cookie:
            token = secrets.token_urlsafe(32)
        request.state.owner = hashlib.sha256(token.encode()).hexdigest()
        response = await call_next(request)
        if new_cookie and request.url.path.startswith("/api/"):
            response.set_cookie(
                COOKIE, token, httponly=True, secure=config.secure_cookie,
                samesite="lax", max_age=60 * 60 * 24 * 30, path="/",
            )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        else:
            policy = (
                "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data:; font-src 'self'; connect-src 'self'; "
                "object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
            )
            if request.url.path in {"/docs", "/redoc", "/docs/oauth2-redirect"}:
                policy = (
                    "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
                    "img-src 'self' data: https://fastapi.tiangolo.com; "
                    "font-src 'self' https://fonts.gstatic.com; connect-src 'self'; "
                    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
                )
            response.headers["Content-Security-Policy"] = policy
        return response

    def get_owned(request: Request, run_id: str) -> dict:
        run = app.state.store.get(run_id, request.state.owner)
        if run is None:
            raise HTTPException(404, "Research run not found in this browser session.")
        return run

    def live_available() -> bool:
        return bool(config.allow_live and config.owner_token and settings.tavily_api_key and
                    (settings.gemini_api_key or settings.anthropic_api_key))

    @app.get("/api/health")
    def health():
        return {
            "status": "ok", "version": VERSION,
            "providers": {
                "demo": {"configured": True, "model": "curated"},
                "gemini": {"configured": bool(settings.gemini_api_key), "model": settings.gemini_model},
                "anthropic": {"configured": bool(settings.anthropic_api_key), "model": settings.anthropic_model},
            },
            "search_configured": bool(settings.tavily_api_key), "live_enabled": live_available(),
            "auth_required": bool(config.owner_token),
            "limits": {"max_rounds": 3, "max_sources": 12},
            "history_scope": "browser_session",
        }

    @app.get("/api/examples")
    def examples():
        return {"examples": list_examples()}

    @app.get("/api/runs")
    def runs(request: Request):
        return {"runs": app.state.store.list(request.state.owner, config.max_history)}

    @app.post("/api/runs", status_code=202)
    def start_run(payload: StartResearch, request: Request):
        data = payload.model_dump()
        if payload.mode == "demo":
            if not payload.example_id:
                raise HTTPException(422, "Choose a curated example for demo mode. Custom topics require live mode.")
            try:
                example = load_example(payload.example_id)
            except ValueError:
                raise HTTPException(422, "Unknown demo example.") from None
            data["topic"], data["provider"] = example["topic"], "demo"
        else:
            if not 8 <= len(payload.topic) <= 500:
                raise HTTPException(422, "Enter a research question between 8 and 500 characters.")
            if payload.provider not in {"gemini", "anthropic"}:
                raise HTTPException(422, "Choose Gemini or Claude for live research.")
            if not config.allow_live or not config.owner_token:
                raise HTTPException(403, "Live research is disabled. The owner must enable it and configure an access token.")
            supplied = request.headers.get("x-groundwork-token", "")
            if not hmac.compare_digest(supplied.encode("utf-8"), config.owner_token.encode("utf-8")):
                raise HTTPException(401, "Enter the owner's live-access token in Settings.")
            if not settings.tavily_api_key:
                raise HTTPException(503, "Live search is not configured. Set TAVILY_API_KEY on the server.")
            if not getattr(settings, f"{payload.provider}_api_key"):
                raise HTTPException(503, f"The selected {payload.provider} provider is not configured on the server.")
            data["example_id"] = None
        address = request.client.host if request.client else "unknown"
        if not limiter.accept(address):
            raise HTTPException(429, "Too many research requests. Please wait a minute.", headers={"Retry-After": "60"})
        try:
            return app.state.service.start(request.state.owner, data)
        except CapacityError as exc:
            raise HTTPException(409, str(exc)) from None

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str, request: Request):
        return get_owned(request, run_id)

    @app.post("/api/runs/{run_id}/cancel")
    def cancel_run(run_id: str, request: Request):
        run = get_owned(request, run_id)
        if run["status"] in TERMINAL:
            return run
        return app.state.service.cancel(run_id)

    @app.delete("/api/runs/{run_id}", status_code=204)
    def delete_run(run_id: str, request: Request):
        run = get_owned(request, run_id)
        if run["status"] not in TERMINAL:
            raise HTTPException(409, "Cancel this research run before deleting it.")
        app.state.store.delete(run_id, request.state.owner)
        return Response(status_code=204)

    @app.get("/api/runs/{run_id}/export")
    def download(run_id: str, request: Request, format: Literal["markdown", "html", "json"] = "markdown"):
        run = get_owned(request, run_id)
        if run["status"] != "completed":
            raise HTTPException(409, "A completed research report is required for export.")
        content, media_type, filename = export_run(run, format)
        return Response(
            content=content, media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @app.get("/api/runs/{run_id}/audit")
    def run_audit(run_id: str, request: Request, download: bool = False):
        run = get_owned(request, run_id)
        if run["status"] != "completed":
            raise HTTPException(409, "The integrity audit requires a completed research report.")
        result = audit_run(run)
        if download:
            return Response(
                content=json.dumps(result, indent=2, ensure_ascii=False),
                media_type="application/json",
                headers={"Content-Disposition": f'attachment; filename="groundwork-audit-{run_id[:12]}.json"'},
            )
        return result

    @app.get("/api/runs/{run_id}/challenge")
    def read_challenge(run_id: str, request: Request, download: bool = False):
        run = get_owned(request, run_id)
        if run["status"] != "completed":
            raise HTTPException(409, "Complete the report before challenging its claims.")
        result = run.get("claim_challenge") or preview_challenge(run)
        if download:
            if result.get("status") in {"queued", "running"}:
                raise HTTPException(409, "The claim challenge is still running.")
            return Response(content=json.dumps(result, indent=2, ensure_ascii=False),
                            media_type="application/json",
                            headers={"Content-Disposition": f'attachment; filename="groundwork-claim-challenge-{run_id[:12]}.json"'})
        return result

    @app.post("/api/runs/{run_id}/challenge", status_code=202)
    def start_challenge(run_id: str, payload: StartClaimChallenge, request: Request):
        run = get_owned(request, run_id)
        if run["status"] != "completed":
            raise HTTPException(409, "Complete the report before challenging its claims.")
        # Return existing analysis with no new provider calls: repeated clicks are idempotent.
        if run.get("claim_challenge"):
            return run["claim_challenge"]
        if not config.allow_live or not config.owner_token:
            raise HTTPException(403, "Live claim challenge is disabled on this deployment.")
        supplied = request.headers.get("x-groundwork-token", "")
        if not hmac.compare_digest(supplied.encode("utf-8"), config.owner_token.encode("utf-8")):
            raise HTTPException(401, "Enter the owner's access token in Settings.")
        if not settings.tavily_api_key or not getattr(settings, f"{payload.provider}_api_key"):
            raise HTTPException(503, "Selected model or counter-evidence search is not configured.")
        address = request.client.host if request.client else "unknown"
        if not limiter.accept(address):
            raise HTTPException(429, "Too many research requests. Retry later.", headers={"Retry-After": "60"})
        try:
            return app.state.challenge_service.start(
                run, provider=payload.provider, max_claims=payload.max_claims,
            )
        except ChallengeCapacityError as exc:
            raise HTTPException(409, str(exc)) from None

    @app.get("/api/benchmark")
    def benchmark(download: bool = False):
        from server.benchmark import evaluate_benchmark
        result = evaluate_benchmark()
        if download:
            return Response(content=json.dumps(result, indent=2, ensure_ascii=False),
                            media_type="application/json",
                            headers={"Content-Disposition": 'attachment; filename="groundwork-provenance-benchmark.json"'})
        return result

    @app.get("/api/benchmark/review-template")
    def benchmark_review_template():
        from server.benchmark import review_template
        result = review_template()
        return Response(content=json.dumps(result, indent=2, ensure_ascii=False),
                        media_type="application/json",
                        headers={"Content-Disposition": 'attachment; filename="groundwork-semantic-review-template.json"'})

    @app.get("/api/benchmark/runs")
    def benchmark_session_runs(request: Request):
        from server.benchmark import summarize_session_runs
        return summarize_session_runs(app.state.store.list(request.state.owner, config.max_history))

    @app.get("/api/evaluation")
    def evaluation():
        from server.evaluation import evaluate
        return evaluate()

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "API route not found.")
        if any(part.startswith(".") for part in Path(path).parts):
            raise HTTPException(404, "File not found.")
        dist = config.frontend_dir.resolve()
        candidate = (dist / path).resolve()
        if not candidate.is_relative_to(dist):
            raise HTTPException(404, "File not found.")
        if path and candidate.is_file():
            return FileResponse(candidate)
        if path and Path(path).suffix:
            raise HTTPException(404, "Asset not found.")
        index = dist / "index.html"
        if index.is_file():
            return FileResponse(index)
        return HTMLResponse(
            "<h1>GroundWork API is running</h1><p>Build the interface with "
            "<code>cd frontend &amp;&amp; npm ci &amp;&amp; npm run build</code>, "
            "then reload this page.</p><p><a href='/docs'>API documentation</a></p>",
            status_code=503,
        )

    return app


app = create_app()
