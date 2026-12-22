"""Background jobs: long analyses and separations run off the request thread.

An hour of audio takes minutes to analyse. Instead of holding an HTTP request open that long,
the client starts a job, polls it, and reads the USR when it is done. The pipeline already
saves the USR after every stage, so a job's progress is simply which stages are finished.

Jobs run one at a time (each is CPU- and memory-bound; two at once would only compete), live
in this process's memory, and are idempotent: starting a job that is already running returns
the running one.
"""

from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Callable, Literal

from pydantic import BaseModel

logger = logging.getLogger("freewave.jobs")

JobKind = Literal["analysis", "separation", "speech"]
KINDS: tuple[JobKind, ...] = ("analysis", "separation", "speech")
JobState = Literal["queued", "running", "done", "error"]


class Job(BaseModel):
    audio_id: str
    kind: JobKind
    state: JobState
    stage: str | None = None
    stages_done: int = 0
    stages_total: int = 0
    error: str | None = None
    started_at: datetime
    finished_at: datetime | None = None
    estimated_s: float | None = None


_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="freewave-job")
_jobs: dict[tuple[str, str], Job] = {}
_guard = threading.Lock()


def get(audio_id: str, kind: JobKind) -> Job | None:
    with _guard:
        job = _jobs.get((audio_id, kind))
        return job.model_copy() if job else None


def _message(exc: Exception) -> str:
    """What the client is told: a domain error's own message; anything else stays in the log."""
    from app.core.errors import FreeWaveError

    if isinstance(exc, FreeWaveError):
        return exc.message
    return "Processing stopped because of an internal error. The server log has the details."


def start(audio_id: str, kind: JobKind, work: Callable[[Callable[[str, int, int], None]], None], *,
          estimated_s: float | None = None) -> Job:
    """Queue ``work(progress)``; ``progress(stage, done, total)`` updates the job as it goes."""
    with _guard:
        running = _jobs.get((audio_id, kind))
        if running and running.state in ("queued", "running"):
            return running.model_copy()
        job = Job(audio_id=audio_id, kind=kind, state="queued", started_at=datetime.now(timezone.utc),
                  estimated_s=estimated_s)
        _jobs[(audio_id, kind)] = job

    def progress(stage: str, done: int, total: int) -> None:
        with _guard:
            job.state, job.stage, job.stages_done, job.stages_total = "running", stage, done, total

    def run() -> None:
        t0 = time.perf_counter()
        with _guard:
            job.state = "running"
        try:
            work(progress)
            with _guard:
                job.state, job.stage = "done", None
                job.stages_done = job.stages_total
        except Exception as exc:  # reported to the client through the job, and logged in full here
            logger.exception("job failed audio_id=%s kind=%s", audio_id, kind)
            with _guard:
                job.state, job.error = "error", _message(exc)
        finally:
            with _guard:
                job.finished_at = datetime.now(timezone.utc)
            logger.info("job audio_id=%s kind=%s state=%s s=%.1f", audio_id, kind, job.state,
                        time.perf_counter() - t0)

    _executor.submit(run)
    return job.model_copy()


def forget(audio_id: str) -> None:
    """Drop finished jobs of a deleted recording."""
    with _guard:
        for key in [k for k, j in _jobs.items() if k[0] == audio_id and j.state in ("done", "error")]:
            del _jobs[key]
