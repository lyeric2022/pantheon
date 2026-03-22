from __future__ import annotations

import asyncio
import html
import json
import os
import queue
import threading
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field

from pantheon_lab.agent import run_agent_loop
from pantheon_lab.llm import ChatCompletionsClient
from pantheon_lab.paths import (
    apply_repo_dotenv_llm_overrides,
    apply_repo_ingest_secret_override,
    default_data_dir,
    load_env_files,
)
from pantheon_lab.store import Store
from pantheon_lab.tools import ToolRuntime

_TEMPLATE = Path(__file__).resolve().parent / "templates" / "dashboard.html"
_PROFILE_PATH = Path(__file__).resolve().parent / "data" / "uploaded_intelligence_profile.md"

# Hardcoded Cloudflare ingest (temporary). Override with INBOUND_URL in .env anytime.
DEFAULT_CLOUDFLARE_INGEST_URL = "https://pantheon-inbound.ly-eric2022.workers.dev/ingest"

DEFAULT_IRL_GOAL = """**Environment**
- You use tools against a **workspace** folder (default `workspace/`): list, read, write, and append files (e.g. `mission_log.md`, `notes/`). Optional `run_shell` exists; use only on trusted machines.
- When the server has **`INBOUND_URL`** and **`INGEST_SECRET`**, the **post_inbox** tool POSTs JSON to that URL with `Authorization: Bearer …` so the operator (Eric) can see it in the Cloudflare Worker logs.

**Task**
- Ground on the workspace, do what this run needs, and leave short, accurate updates in `mission_log.md` or `notes/` when you change something that matters.
- Use **post_inbox** only for a useful ping to Eric; keep it brief (what you did, one path, one question or next step) unless he asked for more detail."""


def _load_profile() -> str:
    return _PROFILE_PATH.read_text(encoding="utf-8")


def _apply_hardcoded_inbound_url() -> None:
    if not os.environ.get("INBOUND_URL", "").strip():
        os.environ["INBOUND_URL"] = DEFAULT_CLOUDFLARE_INGEST_URL


def _render_dashboard_html() -> str:
    raw = _TEMPLATE.read_text(encoding="utf-8")
    prof = html.escape(_load_profile())
    goal = html.escape(DEFAULT_IRL_GOAL)
    return raw.replace("___INJECT_PROFILE___", prof).replace("___INJECT_GOAL___", goal)


def _coalesce_run_goal(goal: str) -> str:
    g = (goal or "").strip()
    if not g or "___INJECT" in g:
        return DEFAULT_IRL_GOAL
    return g


def _coalesce_run_personality(personality: str) -> str:
    p = (personality or "").strip()
    if not p or "___INJECT" in p:
        return _load_profile().strip()
    return p


class RunBody(BaseModel):
    goal: str = ""
    personality: str = ""
    max_steps: int = Field(12, ge=1, le=64)
    workspace: str = "workspace"


def create_app() -> FastAPI:
    load_env_files()
    apply_repo_dotenv_llm_overrides()
    apply_repo_ingest_secret_override()
    _apply_hardcoded_inbound_url()
    app = FastAPI(title="Pantheon Lab", version="0.1.0")

    # run_id -> sync Queue of event dicts
    _runs: dict[str, queue.Queue[dict[str, Any]]] = {}
    _lock = threading.Lock()

    @app.get("/", response_class=HTMLResponse)
    async def index() -> HTMLResponse:
        return HTMLResponse(
            _render_dashboard_html(),
            headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
        )

    @app.get("/api/ui-defaults")
    async def ui_defaults() -> dict[str, str]:
        """Real profile + goal for clients that still have ___INJECT___ placeholders (cache / static HTML)."""
        return {"profile": _load_profile(), "goal": DEFAULT_IRL_GOAL}

    @app.post("/api/run")
    async def start_run(body: RunBody) -> dict[str, str]:
        run_id = str(uuid.uuid4())
        q: queue.Queue[dict[str, Any]] = queue.Queue()
        with _lock:
            _runs[run_id] = q

        workspace_path = Path(body.workspace)
        data_dir = default_data_dir()

        def worker() -> None:
            load_env_files()
            apply_repo_dotenv_llm_overrides()
            apply_repo_ingest_secret_override()
            _apply_hardcoded_inbound_url()
            try:
                db_path = data_dir / "pantheon_lab.sqlite3"
                store = Store(db_path)
                runtime = ToolRuntime(workspace_path)

                def on_event(ev: dict[str, Any]) -> None:
                    q.put(ev)

                goal = _coalesce_run_goal(body.goal)
                personality = _coalesce_run_personality(body.personality)

                client = ChatCompletionsClient.from_env()
                run_agent_loop(
                    goal=goal,
                    workspace=runtime,
                    store=store,
                    max_steps=body.max_steps,
                    client=client,
                    personality=personality,
                    on_event=on_event,
                )
            except Exception as exc:  # noqa: BLE001 — surface to UI
                q.put({"type": "error", "message": str(exc)})
            finally:
                q.put({"type": "done"})

        threading.Thread(target=worker, name=f"pantheon-run-{run_id[:8]}", daemon=True).start()
        return {"run_id": run_id}

    @app.get("/api/runs/{run_id}/events")
    async def stream_events(run_id: str) -> StreamingResponse:
        with _lock:
            q = _runs.get(run_id)
        if q is None:
            raise HTTPException(status_code=404, detail="Unknown run_id")

        async def gen():
            try:
                while True:
                    item = await asyncio.to_thread(q.get)
                    line = f"data: {json.dumps(item, ensure_ascii=False)}\n\n"
                    yield line
                    t = item.get("type")
                    if t in ("done", "error", "abort"):
                        break
            finally:
                with _lock:
                    _runs.pop(run_id, None)

        return StreamingResponse(
            gen(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    return app
