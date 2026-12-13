"""Bounded background execution; durable snapshots are the progress protocol."""

from __future__ import annotations

import copy
import logging
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Callable

from groundwork.config import Settings
from groundwork.engine import ResearchCancelled, run_research
from server.store import RunStore, utcnow

log = logging.getLogger(__name__)
TERMINAL = {"completed", "failed", "cancelled"}
RESULT_FIELDS = {"questions", "sources", "claims", "gaps", "contradictions", "report", "metrics", "warnings"}


class CapacityError(ValueError):
    pass


def empty_metrics() -> dict:
    return {
        "sources": 0, "claims": 0, "verified_claims": 0, "quote_match_rate": 0,
        "citation_validity": 0, "coverage": 0, "duration_ms": 0, "llm_calls": 0,
        "search_calls": 0, "input_tokens": 0, "output_tokens": 0,
    }


class RunService:
    def __init__(
        self, store: RunStore, settings: Settings, *, engine: Callable = run_research,
        max_workers: int = 2, max_active: int = 4, max_history: int = 50,
        max_total: int = 1000,
    ):
        self.store, self.settings, self.engine = store, settings, engine
        self.max_active, self.max_history, self.max_total = max_active, max_history, max_total
        self._pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="groundwork")
        self._controls: dict[str, threading.Event] = {}
        self._lock = threading.RLock()
        self._closed = False

    def start(self, owner: str, request: dict) -> dict:
        with self._lock:
            if self._closed:
                raise CapacityError("The server is shutting down. Try again shortly.")
            if self.store.count(owner=owner, active_only=True):
                raise CapacityError("You already have a research run in progress. Finish or cancel it first.")
            if len(self._controls) >= self.max_active:
                raise CapacityError("The research queue is full. Try again after another run finishes.")
            if self.store.count(owner=owner) >= self.max_history:
                raise CapacityError("Your research history is full. Delete an older run before starting another.")
            if self.store.count() >= self.max_total:
                raise CapacityError("This demo server has reached its history limit. Contact the project owner.")
            now = utcnow()
            run = {
                "id": str(uuid.uuid4()), "topic": request["topic"], "mode": request["mode"],
                "provider": request["provider"], "example_id": request.get("example_id"),
                "status": "queued", "stage": "queued", "progress": 0, "created_at": now,
                "updated_at": now, "finished_at": None,
                "options": {"max_rounds": request["max_rounds"], "max_sources": request["max_sources"]},
                "questions": [], "sources": [], "claims": [], "gaps": [], "contradictions": [],
                "events": [{"id": 1, "at": now, "stage": "queued", "message": "Research queued.", "kind": "info"}],
                "report": None, "metrics": empty_metrics(), "error": None, "warnings": [],
            }
            self.store.create(owner, run)
            stop = threading.Event()
            self._controls[run["id"]] = stop
            future = self._pool.submit(self._execute, run["id"], request, stop)
            future.add_done_callback(lambda _f: self._release(run["id"]))
            return copy.deepcopy(run)

    def _release(self, run_id: str) -> None:
        with self._lock:
            self._controls.pop(run_id, None)

    def _execute(self, run_id: str, request: dict, stop: threading.Event) -> None:
        started = time.monotonic()
        def begin(run: dict) -> None:
            if run["status"] not in TERMINAL:
                run["status"] = "running"
        self.store.update(run_id, begin)

        def emit(event: dict) -> None:
            if stop.is_set():
                raise ResearchCancelled("Research cancelled.")
            def update(run: dict) -> None:
                if run["status"] in TERMINAL:
                    return
                run["stage"] = str(event.get("stage", run["stage"]))
                run["progress"] = max(run["progress"], min(99, max(0, int(event.get("progress", run["progress"])))))
                for key, value in event.get("patch", {}).items():
                    if key in RESULT_FIELDS:
                        run[key] = value
                run["events"].append({
                    "id": run["events"][-1]["id"] + 1 if run["events"] else 1, "at": utcnow(),
                    "stage": run["stage"], "message": str(event.get("message", ""))[:1000],
                    "kind": "warning" if event.get("kind") == "warning" else "info",
                })
                run["events"] = run["events"][-160:]
            self.store.update(run_id, update)

        try:
            if stop.is_set():
                raise ResearchCancelled("Research cancelled.")
            result = self.engine(request, settings=self.settings, emit=emit, cancelled=stop.is_set)
            if stop.is_set():
                raise ResearchCancelled("Research cancelled.")
            def complete(run: dict) -> None:
                if run["status"] in TERMINAL:
                    return
                run.update({key: value for key, value in result.items() if key in RESULT_FIELDS})
                run["metrics"]["duration_ms"] = round((time.monotonic() - started) * 1000)
                run["status"], run["stage"], run["progress"] = "completed", "completed", 100
                run["finished_at"] = utcnow()
                run["events"].append({
                    "id": run["events"][-1]["id"] + 1, "at": utcnow(), "stage": "completed",
                    "message": "Report ready. Inspect the linked evidence and limitations.", "kind": "info",
                })
            self.store.update(run_id, complete)
        except ResearchCancelled as exc:
            self._record_usage(run_id, exc)
            self._finish(run_id, "cancelled", None, started)
        except Exception as exc:
            # Never expose raw HTTP/provider responses, request headers or stack traces.
            log.warning("Research failed (%s)", type(exc).__name__)
            safe_error = getattr(exc, "public_message", None)
            if not isinstance(safe_error, str) or not safe_error.strip():
                safe_error = "Research could not finish. Check provider configuration and availability, then try again."
            self._record_usage(run_id, exc)
            self._finish(run_id, "failed", safe_error[:500], started)

    def _record_usage(self, run_id: str, exc: Exception) -> None:
        """Keep observed usage even when a provider operation did not finish the run."""
        usage = getattr(exc, "usage_metrics", {})
        if not isinstance(usage, dict):
            return
        allowed = {"llm_calls", "search_calls", "input_tokens", "output_tokens"}
        counters = {
            key: value for key, value in usage.items()
            if key in allowed and isinstance(value, int) and not isinstance(value, bool) and value >= 0
        }
        if counters:
            self.store.update(run_id, lambda run: run["metrics"].update(counters))

    def _finish(self, run_id: str, status: str, error: str | None, started: float | None) -> None:
        def update(run: dict) -> None:
            if run["status"] in TERMINAL:
                return
            run["status"], run["error"], run["finished_at"] = status, error, utcnow()
            elapsed = (
                time.monotonic() - started if started is not None else
                (datetime.now(timezone.utc) - datetime.fromisoformat(run["created_at"].replace("Z", "+00:00"))).total_seconds()
            )
            run["metrics"]["duration_ms"] = max(0, round(elapsed * 1000))
            run["events"].append({
                "id": run["events"][-1]["id"] + 1, "at": utcnow(), "stage": run["stage"],
                "message": error or "Research cancelled.", "kind": "warning",
            })
        self.store.update(run_id, update)

    def cancel(self, run_id: str) -> dict | None:
        with self._lock:
            stop = self._controls.get(run_id)
            if stop:
                stop.set()
        self._finish(run_id, "cancelled", None, None)
        return self.store.get(run_id)

    def close(self) -> None:
        with self._lock:
            self._closed = True
            ids = list(self._controls)
        for run_id in ids:
            self.cancel(run_id)
        self._pool.shutdown(wait=True, cancel_futures=True)
