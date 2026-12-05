"""Shared logging/error wrapper for agent nodes."""

import functools
import logging
from collections.abc import Callable

from langchain_core.runnables import RunnableConfig

from app.agents.context import AnalysisCancelled, Timer, get_ctx
from app.agents.state import AnalysisState

log = logging.getLogger(__name__)

SUPERVISOR = "supervisor"
DOCUMENT = "document"
CODE = "code"
INTEGRITY = "integrity"
SYSTEM = "system"


def agent_node(agent: str, task: str) -> Callable:
    """Log running/completed/failed around a node. Failures are recorded in state, not raised,
    so the supervisor can decide how to finish the workflow (cancellation is re-raised)."""

    def decorator(fn: Callable[[AnalysisState, RunnableConfig], dict]) -> Callable:
        @functools.wraps(fn)
        def wrapper(state: AnalysisState, config: RunnableConfig) -> dict:
            ctx = get_ctx(config)
            ctx.check_cancelled()
            ctx.log(agent, task, "running")
            with Timer() as timer:
                try:
                    update = fn(state, config)
                except AnalysisCancelled:
                    ctx.log(agent, task, "failed", "Cancelled or timed out.")
                    raise
                except Exception as exc:
                    log.exception("Agent %s failed", agent)
                    ctx.log(agent, task, "failed", f"{type(exc).__name__}: {exc}")
                    return {
                        "errors": [*state.get("errors", []), f"{agent}: {exc}"],
                        "completed_stages": [*state.get("completed_stages", []), agent],
                        "pending_stages": [s for s in state.get("pending_stages", []) if s != agent],
                    }
            message = update.pop("_log_message", None)
            ctx.log(agent, task, "completed", message, None, timer.ms)
            return update

        return wrapper

    return decorator
