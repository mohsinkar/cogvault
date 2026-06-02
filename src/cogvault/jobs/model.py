import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import orjson

from cogvault.paths import jobs_dir

VALID_STATES = ("queued", "running", "done", "failed", "cancelled")


@dataclass
class Job:
    id: str
    kind: str
    spec: dict
    state: str = "queued"

    @property
    def dir(self) -> Path:
        return jobs_dir() / self.id

    @classmethod
    def create(cls, kind: str, spec: dict) -> "Job":
        jid = f"{kind}-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
        j = cls(id=jid, kind=kind, spec=spec, state="queued")
        j.dir.mkdir(parents=True, exist_ok=True)
        (j.dir / "spec.json").write_bytes(orjson.dumps(spec, option=orjson.OPT_INDENT_2))
        j._write_state()
        return j

    @classmethod
    def load(cls, job_id: str) -> "Job":
        d = jobs_dir() / job_id
        spec = orjson.loads((d / "spec.json").read_bytes())
        state_data = orjson.loads((d / "state.json").read_bytes())
        return cls(id=job_id, kind=state_data["kind"], spec=spec, state=state_data["state"])

    def set_state(self, state: str):
        if state not in VALID_STATES:
            raise ValueError(f"invalid state {state}")
        self.state = state
        self._write_state()

    def _write_state(self):
        (self.dir / "state.json").write_bytes(
            orjson.dumps(
                {
                    "id": self.id,
                    "kind": self.kind,
                    "state": self.state,
                    "updated_at": datetime.now(UTC).isoformat(),
                },
                option=orjson.OPT_INDENT_2,
            )
        )
