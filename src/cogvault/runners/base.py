from dataclasses import dataclass
from typing import Any, Protocol


@dataclass
class RunnerRequest:
    persona: str
    input: dict[str, Any]
    schema: dict[str, Any] | None = None
    timeout_seconds: int = 120


@dataclass
class RunnerResult:
    output: dict[str, Any]
    runner: str
    duration_ms: int
    error: str | None = None


class Runner(Protocol):
    name: str

    def available(self) -> bool: ...
    def invoke(self, req: RunnerRequest) -> RunnerResult: ...
