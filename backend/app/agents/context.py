"""Runtime context shared by agents and tools during one analysis run.

Agents stay independent of the database: persistence, corpus access and logging are injected
as callables, which keeps them unit-testable with in-memory fakes.
"""

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from langchain_core.runnables import RunnableConfig

LogSink = Callable[[str, str, str, str | None, dict | None, int | None], None]


class AnalysisCancelled(RuntimeError):
    pass


@dataclass
class RunContext:
    submission_id: int
    run_id: str
    analysis_type: str
    engine: Any
    log_sink: LogSink
    document_corpus: Callable[[set], list]  # excluded ids -> list[TextItem]
    code_corpus: Callable[[set], list]  # excluded ids -> list[CodeItem]
    encoder: Callable | None = None
    llm: Any = None
    persist: Callable[[dict], None] | None = None
    make_report: Callable[[dict], dict | None] | None = None
    semantic_threshold: float | None = None
    code_threshold: float = 60.0
    top_k: int = 8
    max_followup_rounds: int = 2
    perplexity_scorer: Any = None
    cancelled: threading.Event = field(default_factory=threading.Event)

    def log(
        self,
        agent: str,
        task: str,
        status: str,
        message: str | None = None,
        details: dict | None = None,
        duration_ms: int | None = None,
    ) -> None:
        self.log_sink(agent, task, status, message, details, duration_ms)

    def check_cancelled(self) -> None:
        if self.cancelled.is_set():
            raise AnalysisCancelled("Analysis was cancelled or exceeded its time limit.")


def get_ctx(config: RunnableConfig) -> RunContext:
    return config["configurable"]["ctx"]


class Timer:
    def __enter__(self):
        self.start = time.perf_counter()
        return self

    def __exit__(self, *exc):
        self.ms = int((time.perf_counter() - self.start) * 1000)
        return False
