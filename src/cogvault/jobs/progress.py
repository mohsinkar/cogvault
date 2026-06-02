import time
from collections.abc import Iterator
from datetime import UTC, datetime

import orjson

from cogvault.paths import jobs_dir


class ProgressWriter:
    def __init__(self, job):
        self.path = job.dir / "progress.jsonl"

    def emit(self, **fields):
        line = orjson.dumps({"t": datetime.now(UTC).isoformat(), **fields})
        with open(self.path, "ab") as f:
            f.write(line + b"\n")


def tail_progress(job_id: str, follow: bool = True, poll: float = 0.25) -> Iterator[dict]:
    p = jobs_dir() / job_id / "progress.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    pos = 0
    while True:
        if p.exists():
            with open(p, "rb") as f:
                f.seek(pos)
                for line in f:
                    yield orjson.loads(line)
                pos = f.tell()
        if not follow:
            return
        time.sleep(poll)
