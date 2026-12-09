"""
Background jobs. A full report takes 30-90 seconds, longer than browsers and proxies will wait on one
request, so POST returns a job id immediately and the client polls for progress.

Jobs live in memory (fast, and polling needs no database) and the final state is also saved to
MongoDB. Limits: with several server processes each has its own memory, so run ONE process, or move
this to a real queue (Redis + arq/Celery) before scaling out.
"""
import asyncio
import logging
import uuid
from datetime import datetime, timedelta, timezone

log = logging.getLogger("geo.jobs")


class UserFacingError(Exception):
    """An error whose message is safe to show to the user."""


class JobQueueFull(Exception):
    pass


def _now():
    return datetime.now(timezone.utc)


def _iso(dt):
    return dt.isoformat() if dt else None


class Job:
    def __init__(self, request: dict, stages: list):
        self.id = uuid.uuid4().hex
        self.status = "queued"            # queued | running | done | failed
        self.request = request
        self.stages = [{"id": sid, "label": label, "status": "pending", "detail": None} for sid, label in stages]
        self.result = None
        self.error = None
        self.created_at = _now()
        self.started_at = None
        self.finished_at = None

    def to_dict(self, include_result: bool = True) -> dict:
        data = {
            "job_id": self.id,
            "status": self.status,
            "request": self.request,
            "stages": self.stages,
            "error": self.error,
            "created_at": _iso(self.created_at),
            "started_at": _iso(self.started_at),
            "finished_at": _iso(self.finished_at),
        }
        if include_result and self.status == "done":
            data["result"] = self.result
        return data


class Progress:
    """Handed to the pipeline so it can report which stage it is in."""

    def __init__(self, job: Job):
        self._stages = {s["id"]: s for s in job.stages}

    def _set(self, stage_id, status, detail=None):
        stage = self._stages.get(stage_id)
        if stage:
            stage["status"], stage["detail"] = status, detail

    def start(self, stage_id, detail=None): self._set(stage_id, "running", detail)
    def done(self, stage_id, detail=None):  self._set(stage_id, "done", detail)
    def fail(self, stage_id, detail=None):  self._set(stage_id, "failed", detail)
    def skip(self, stage_id, detail=None):  self._set(stage_id, "skipped", detail)

    def finalize(self):
        """When a job ends, nothing may be left looking like it is still going."""
        for s in self._stages.values():
            if s["status"] == "running":
                s["status"], s["detail"] = "failed", s["detail"] or "Interrupted"
            elif s["status"] == "pending":
                s["status"] = "skipped"


class JobManager:
    def __init__(self, max_concurrent=2, max_queued=20, timeout=300, ttl_seconds=3600, persist=None):
        self.max_concurrent = max_concurrent
        self.max_queued = max_queued
        self.timeout = timeout
        self.ttl = timedelta(seconds=ttl_seconds)
        self.persist = persist            # async fn(dict) -> None, best effort
        self._jobs: dict[str, Job] = {}
        self._tasks: set = set()
        self._sem = None
        self._loop = None

    def _ensure_loop(self):
        """The semaphore belongs to one event loop; rebuild it if the loop changed (tests, reloads)."""
        loop = asyncio.get_running_loop()
        if self._loop is not loop:
            self._loop, self._sem = loop, asyncio.Semaphore(self.max_concurrent)

    def _cleanup(self):
        cutoff = _now() - self.ttl
        for job_id in [j.id for j in self._jobs.values() if j.finished_at and j.finished_at < cutoff]:
            del self._jobs[job_id]

    def submit(self, request: dict, stages: list, runner) -> Job:
        """runner: async fn(request, progress) -> result dict. Must be called inside the event loop."""
        self._cleanup()
        waiting = sum(1 for j in self._jobs.values() if j.status == "queued")
        if waiting >= self.max_queued:
            raise JobQueueFull()
        self._ensure_loop()
        job = Job(request, stages)
        self._jobs[job.id] = job
        task = asyncio.create_task(self._run(job, runner))
        self._tasks.add(task)                      # keep a reference, or the task can be garbage collected
        task.add_done_callback(self._tasks.discard)
        return job

    def get(self, job_id: str):
        return self._jobs.get(job_id)

    async def _save(self, job: Job):
        if self.persist:
            try:
                await self.persist(job)
            except Exception:
                log.exception("Could not save job %s", job.id)

    async def _run(self, job: Job, runner):
        progress = Progress(job)
        await self._save(job)                                  # saved as "queued"
        cancelled = False
        try:
            async with self._sem:
                job.status, job.started_at = "running", _now()
                job.result = await asyncio.wait_for(runner(job.request, progress), self.timeout)
                job.status = "done"
        except asyncio.TimeoutError:
            job.status, job.error = "failed", f"The analysis took longer than {self.timeout} seconds and was stopped."
        except UserFacingError as exc:
            job.status, job.error = "failed", str(exc)
        except asyncio.CancelledError:
            job.status, job.error, cancelled = "failed", "Cancelled because the server is shutting down.", True
        except Exception:
            log.exception("Job %s crashed", job.id)
            job.status, job.error = "failed", "The analysis failed unexpectedly."
        finally:
            job.finished_at = _now()
            progress.finalize()
        if not cancelled:
            await self._save(job)
        else:
            raise asyncio.CancelledError()

    async def shutdown(self):
        for task in list(self._tasks):
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)