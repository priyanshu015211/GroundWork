"""Single-process, bounded executor for model-assisted claim challenges."""
from __future__ import annotations

import copy
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from groundwork.config import Settings
from server.claim_challenge import run_claim_challenge
from server.store import RunStore, utcnow

log = logging.getLogger(__name__)


class ChallengeCapacityError(ValueError):
    pass


class ChallengeService:
    def __init__(self, store: RunStore, settings: Settings, *, runner: Callable = run_claim_challenge,
                 max_active: int = 2):
        self.store, self.settings, self.runner = store, settings, runner
        self.max_active = max_active
        self._pool = ThreadPoolExecutor(max_workers=max_active, thread_name_prefix="claim-challenge")
        self._lock = threading.RLock()
        self._active: set[str] = set()

    def start(self, run: dict, *, provider: str, max_claims: int) -> dict:
        run_id = run["id"]
        with self._lock:
            current = self.store.get(run_id)
            if not current or current["status"] != "completed":
                raise ChallengeCapacityError("A completed report is required.")
            previous = current.get("claim_challenge")
            if previous:
                # Retrying the endpoint must never incur another model bill.
                return copy.deepcopy(previous)
            if len(self._active) >= self.max_active:
                raise ChallengeCapacityError("The claim-challenge queue is full.")
            queued = {"run_id": run_id, "mode": "model_assisted", "status": "queued",
                      "provider": provider, "max_claims": max_claims, "started_at": utcnow(),
                      "scope": "Model-assisted evidence assessment, not a fact check."}
            self.store.update(run_id, lambda item: item.update(claim_challenge=queued))
            self._active.add(run_id)
            future = self._pool.submit(self._execute, run_id, provider, max_claims)
            future.add_done_callback(lambda _: self._release(run_id))
            return copy.deepcopy(queued)

    def _release(self, run_id: str) -> None:
        with self._lock:
            self._active.discard(run_id)

    def _execute(self, run_id: str, provider: str, max_claims: int) -> None:
        try:
            self.store.update(run_id, lambda item: item["claim_challenge"].update(status="running"))
            current = self.store.get(run_id)
            result = self.runner(current, settings=self.settings,
                                 provider=provider, max_claims=max_claims)
            if not isinstance(result, dict) or result.get("status") != "completed":
                raise ValueError("Challenge runner returned an invalid result.")
            self.store.update(run_id, lambda item: item.update(claim_challenge=result))
        except Exception as exc:
            # Model, network and payload failures must not expose secrets or raw responses.
            log.warning("Claim challenge failed (%s)", type(exc).__name__)
            def failed(item: dict) -> None:
                item["claim_challenge"] = {
                    "run_id": run_id, "mode": "model_assisted", "status": "failed",
                    "provider": provider, "max_claims": max_claims, "finished_at": utcnow(),
                    "error": "Claim review did not finish. Check provider availability and configuration.",
                    "scope": "No semantic claim has been verified.",
                }
            self.store.update(run_id, failed)

    def close(self) -> None:
        self._pool.shutdown(wait=True, cancel_futures=False)
