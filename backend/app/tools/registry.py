"""Named, logged tools used by the agents. Every invocation is recorded in the agent log."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.agents.context import RunContext, Timer


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    fn: Callable[..., Any]


class ToolError(RuntimeError):
    pass


def run_tool(ctx: RunContext, agent: str, tool: Tool, subject: str, **kwargs) -> Any:
    ctx.check_cancelled()
    with Timer() as timer:
        try:
            result = tool.fn(ctx, **kwargs)
        except Exception as exc:
            ctx.log(agent, f"{tool.name}: {subject}", "failed", f"{type(exc).__name__}: {exc}")
            raise ToolError(f"{tool.name} failed for {subject}: {exc}") from exc
    summary = result.get("_summary") if isinstance(result, dict) else None
    ctx.log(agent, f"{tool.name}: {subject}", "completed", summary, None, timer.ms)
    return result
