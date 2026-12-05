# AGENTS.md: guidance for coding agents and contributors

## Layout

1. **`backend/app/analysis/`**: pure, deterministic engines with **no database access**. Unit-test them directly.
2. **`backend/app/tools/`**: thin, named tool wrappers. `run_tool` logs every call to `agent_logs`.
3. **`backend/app/agents/`**: LangGraph nodes.
   - Agents receive a `RunContext` that supplies corpora, persistence and logging.
   - Agents must never import database sessions.
4. **`backend/app/services/`**: database-aware orchestration, including `analysis_runner.py`, which wires the context.
5. **`frontend/src/services/endpoints.ts`**: the only place the frontend calls the API.

## Rules

1. **Scores are deterministic.** Never let an LLM produce or change a number.
   - `app/agents/llm.py` receives facts only, never uploaded text.
2. **Never execute uploaded code.** Parsing only: `ast`, Tree-sitter or Pygments.
3. **Report honestly.**
   - If a capability is unavailable (for example, cross-lingual matching with the lexical engine), return `None` or `"unavailable"` and add a limitation. Never return a fabricated value.
   - Do not add accuracy figures that `scripts/evaluate.py` did not measure.
4. **Access control.**
   - Every submission lookup goes through `get_submission_for_user`.
   - Students must not see other users' source text: see `redact_for_viewer`.
5. **Schema changes need an Alembic migration:** `alembic revision --autogenerate -m "..."`.
6. **Chart colours** come from `frontend/src/utils/chart.ts`. That palette is validated for colour-vision deficiency.

## Checks to run before committing

```bash
cd backend && ruff check . && ruff format --check . && bandit -c pyproject.toml -r app -q && pytest
cd frontend && npm run lint && npm run typecheck && npm test && npm run build
```

Also install the pre-commit hooks: `pip install pre-commit && pre-commit install`.
