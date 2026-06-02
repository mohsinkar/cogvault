from cogvault.runners.base import RunnerRequest, RunnerResult
from cogvault.runners.pool import RunnerPool


class _Available:
    name = "alpha"

    def __init__(self, fail_n=0):
        self.fail_n = fail_n
        self.calls = 0

    def available(self):
        return True

    def invoke(self, req):
        self.calls += 1
        if self.calls <= self.fail_n:
            return RunnerResult(output={}, runner=self.name, duration_ms=0, error="boom")
        return RunnerResult(output={"ok": True}, runner=self.name, duration_ms=1)


class _Unavailable:
    name = "beta"

    def available(self):
        return False

    def invoke(self, req):
        raise RuntimeError("should not be called")


def test_pool_uses_first_available():
    a = _Available()
    pool = RunnerPool(runners=[a])
    res = pool.invoke(RunnerRequest(persona="x", input={}))
    assert res.error is None
    assert res.output == {"ok": True}


def test_pool_skips_unavailable():
    u = _Unavailable()
    a = _Available()
    pool = RunnerPool(runners=[u, a])
    res = pool.invoke(RunnerRequest(persona="x", input={}))
    assert res.error is None
    assert a.calls == 1


def test_pool_retries_on_failure_then_succeeds():
    a = _Available(fail_n=1)
    pool = RunnerPool(runners=[a], retries=2)
    res = pool.invoke(RunnerRequest(persona="x", input={}))
    assert res.error is None
    assert a.calls == 2


def test_pool_falls_through_after_all_retries_fail():
    a = _Available(fail_n=5)
    pool = RunnerPool(runners=[a], retries=2)
    res = pool.invoke(RunnerRequest(persona="x", input={}))
    assert res.error == "boom"
