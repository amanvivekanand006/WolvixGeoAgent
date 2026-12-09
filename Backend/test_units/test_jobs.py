import asyncio
from datetime import timedelta
from orchestrator.jobs import JobManager, JobQueueFull, UserFacingError, Progress, _now

STAGES = [("a", "Stage A"), ("b", "Stage B"), ("c", "Stage C")]

def go(coro): return asyncio.run(coro)

async def wait_done(job, secs=5):
    for _ in range(int(secs / 0.01)):
        if job.status in ("done", "failed"): return
        await asyncio.sleep(0.01)
    raise AssertionError(f"job stuck in {job.status}")

# ---------- 1. normal flow, saved when queued and when finished ----------
async def t1():
    saved = []
    async def persist(job): saved.append((job.status, job.result))
    m = JobManager(persist=persist)
    async def runner(req, progress):
        progress.start("a"); await asyncio.sleep(0.02); progress.done("a", "ok"); progress.skip("b", "off"); progress.start("c"); progress.done("c")
        return {"echo": req["x"]}
    job = m.submit({"x": 1}, STAGES, runner)
    assert job.status == "queued" and m.get(job.id) is job and all(s["status"] == "pending" for s in job.stages)
    await wait_done(job)
    d = job.to_dict()
    assert d["status"] == "done" and d["result"] == {"echo": 1} and [s["status"] for s in job.stages] == ["done", "skipped", "done"] and d["finished_at"] and d["started_at"]
    assert [s for s, _ in saved] == ["queued", "done"] and saved[1][1] == {"echo": 1}
    assert "result" not in m.submit({"x": 2}, STAGES, runner).to_dict(), "no result before the job is done"
    await m.shutdown()
    print("1. queued -> running -> done; saved at both ends; stages tracked")
go(t1())

# ---------- 2. concurrency limit ----------
async def t2():
    m = JobManager(max_concurrent=2); state = {"now": 0, "peak": 0}
    async def runner(req, progress):
        state["now"] += 1; state["peak"] = max(state["peak"], state["now"]); await asyncio.sleep(0.05); state["now"] -= 1; return {}
    jobs = [m.submit({}, STAGES, runner) for _ in range(6)]
    for j in jobs: await wait_done(j)
    assert state["peak"] == 2 and all(j.status == "done" for j in jobs)
    print("2. 6 jobs, limit 2 -> peak running =", state["peak"])
go(t2())

# ---------- 3. queue limit protects the server ----------
async def t3():
    m = JobManager(max_concurrent=1, max_queued=2)
    async def runner(req, progress): await asyncio.sleep(0.1)
    a, b = m.submit({}, STAGES, runner), m.submit({}, STAGES, runner)
    try: m.submit({}, STAGES, runner); raise SystemExit("third should be refused")
    except JobQueueFull: pass
    await wait_done(a); await wait_done(b)
    m.submit({}, STAGES, runner)   # room again
    await m.shutdown(); print("3. queue full -> JobQueueFull; accepted again once there is room")
go(t3())

# ---------- 4. timeout, user-facing errors, unexpected errors ----------
async def t4():
    m = JobManager(timeout=0.1)
    async def slow(req, progress): progress.start("a"); await asyncio.sleep(5)
    j = m.submit({}, STAGES, slow); await wait_done(j)
    assert j.status == "failed" and "longer than 0.1 seconds" in j.error and [s["status"] for s in j.stages] == ["failed", "skipped", "skipped"], (j.error, j.stages)
    async def friendly(req, progress): progress.start("a"); raise UserFacingError("Website returned HTTP 403.")
    j = m.submit({}, STAGES, friendly); await wait_done(j); assert j.status == "failed" and j.error == "Website returned HTTP 403."
    async def crash(req, progress): raise KeyError("SECRET_TOKEN=abc123 internal detail")
    j = m.submit({}, STAGES, crash); await wait_done(j)
    assert j.status == "failed" and j.error == "The analysis failed unexpectedly." and "SECRET" not in str(j.to_dict()), "internal errors must not leak"
    print("4. timeout / user-facing error / crash -> failed with safe messages; no leaked internals")
go(t4())

# ---------- 5. saving problems never break a job ----------
async def t5():
    async def persist(job): raise RuntimeError("mongo down")
    m = JobManager(persist=persist)
    async def ok(req, progress): return {"fine": True}
    j = m.submit({}, STAGES, ok); await wait_done(j); assert j.status == "done" and j.result == {"fine": True}
    print("5. database failure while saving -> job still completes")
go(t5())

# ---------- 6. old finished jobs are forgotten ----------
async def t6():
    m = JobManager(ttl_seconds=3600)
    async def ok(req, progress): return {}
    old = m.submit({}, STAGES, ok); await wait_done(old)
    old.finished_at = _now() - timedelta(hours=2)
    fresh = m.submit({}, STAGES, ok); await wait_done(fresh)
    assert m.get(old.id) is None and m.get(fresh.id) is fresh
    print("6. finished jobs older than the TTL are removed from memory")
go(t6())

# ---------- 7. shutdown cancels running jobs cleanly ----------
async def t7():
    m = JobManager()
    async def forever(req, progress): progress.start("a"); await asyncio.sleep(60)
    j = m.submit({}, STAGES, forever); await asyncio.sleep(0.05); assert j.status == "running"
    await m.shutdown()
    assert j.status == "failed" and "shutting down" in j.error and j.stages[0]["status"] == "failed"
    print("7. shutdown cancels a running job and marks it failed")
go(t7())

# ---------- 8. a job can be created from different event loops (tests, reloads) ----------
m = JobManager(max_concurrent=1)
async def one():
    async def ok(req, progress): await asyncio.sleep(0.01); return {}
    j = m.submit({}, STAGES, ok); await wait_done(j); return j.status
assert go(one()) == "done" and go(one()) == "done"
print("8. same manager across two event loops works")
print("\nALL JOB TESTS PASSED")