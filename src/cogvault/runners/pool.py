from cogvault.runners.base import Runner, RunnerRequest, RunnerResult


class RunnerPool:
    def __init__(self, runners: list[Runner], retries: int = 2):
        self.runners = runners
        self.retries = retries

    def invoke(self, req: RunnerRequest) -> RunnerResult:
        last = None
        for r in self.runners:
            if not r.available():
                continue
            for _ in range(self.retries):
                res = r.invoke(req)
                if res.error is None:
                    return res
                last = res
        if last:
            return last
        raise RuntimeError("no runner available")
