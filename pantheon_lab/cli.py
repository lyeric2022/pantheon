from __future__ import annotations

import argparse
from pathlib import Path

from pantheon_lab.agent import run_agent_loop
from pantheon_lab.demo import run_demo
from pantheon_lab.llm import ChatCompletionsClient
from pantheon_lab.paths import (
    apply_repo_dotenv_llm_overrides,
    apply_repo_ingest_secret_override,
    default_data_dir,
    load_env_files,
)
from pantheon_lab.store import Store
from pantheon_lab.tools import ToolRuntime
from pantheon_lab.workspace_reset import reset_workspace


def main() -> None:
    load_env_files()
    apply_repo_dotenv_llm_overrides()
    apply_repo_ingest_secret_override()
    parser = argparse.ArgumentParser(prog="pantheon-lab", description="Persistent bounded agent lab")
    sub = parser.add_subparsers(dest="command", required=True)

    p_demo = sub.add_parser("demo", help="Run canned tool sequence (no API key)")
    p_demo.add_argument("--workspace", type=Path, default=Path("workspace"), help="Agent workspace root")
    p_demo.add_argument("--data-dir", type=Path, default=None, help="SQLite directory (default: ./data)")

    p_run = sub.add_parser("run", help="Run tool loop via OpenAI-compatible Chat Completions HTTP API")
    p_run.add_argument("--workspace", type=Path, default=Path("workspace"), help="Agent workspace root")
    p_run.add_argument("--data-dir", type=Path, default=None, help="SQLite directory (default: ./data)")
    p_run.add_argument("--goal", type=str, required=True, help="High-level task for the agent")
    p_run.add_argument("--max-steps", type=int, default=12)
    p_run.add_argument(
        "--provider",
        type=str,
        default=None,
        choices=("openai", "google"),
        help="Preset for LLM_BASE_URL and default model (overrides LLM_PROVIDER env if set)",
    )
    p_run.add_argument(
        "--base-url",
        type=str,
        default=None,
        help="Chat Completions base URL (prefix before /chat/completions). Overrides preset.",
    )
    p_run.add_argument(
        "--model",
        type=str,
        default=None,
        help="Model id for the provider (e.g. gpt-5.4-mini, gemini-3-flash-preview).",
    )

    p_ui = sub.add_parser("ui", help="FastAPI web UI with live SSE observability")
    p_ui.add_argument("--host", default="127.0.0.1", help="Bind address (default: localhost only)")
    p_ui.add_argument("--port", type=int, default=8765, help="Port (default: 8765)")
    p_ui.add_argument(
        "--reload",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Restart server when Python files change (default: on). Use --no-reload for a stable process.",
    )

    p_reset = sub.add_parser(
        "reset-workspace",
        help="Restore workspace/ to seed mission_log + notes (deletes other files under that directory)",
    )
    p_reset.add_argument("--workspace", type=Path, default=Path("workspace"), help="Workspace root")
    p_reset.add_argument(
        "--dry-run",
        action="store_true",
        help="Print paths that would be written or removed, without changing disk",
    )

    args = parser.parse_args()

    if args.command == "demo":
        data_dir = args.data_dir or default_data_dir()
        data_dir.mkdir(parents=True, exist_ok=True)
        db_path = data_dir / "pantheon_lab.sqlite3"
        store = Store(db_path)
        workspace = ToolRuntime(args.workspace)
        run_demo(workspace=workspace, store=store)
        print(f"SQLite log: {db_path}")
        print(f"Workspace: {workspace.workspace}")
        return

    if args.command == "run":
        data_dir = args.data_dir or default_data_dir()
        data_dir.mkdir(parents=True, exist_ok=True)
        db_path = data_dir / "pantheon_lab.sqlite3"
        store = Store(db_path)
        workspace = ToolRuntime(args.workspace)
        client = ChatCompletionsClient.from_env(
            provider=args.provider,
            base_url=args.base_url,
            model=args.model,
        )
        text = run_agent_loop(
            goal=args.goal,
            workspace=workspace,
            store=store,
            max_steps=args.max_steps,
            client=client,
        )
        print(text)
        print(f"\nSQLite log: {db_path}")
        print(f"Workspace: {workspace.workspace}")
        return

    if args.command == "reset-workspace":
        written, removed = reset_workspace(args.workspace, dry_run=args.dry_run)
        mode = "dry-run — no changes" if args.dry_run else "done"
        print(f"reset-workspace ({mode}): {args.workspace.resolve()}")
        print("written:", ", ".join(written) if written else "(none)")
        print("removed:", ", ".join(removed) if removed else "(none)")
        return

    if args.command == "ui":
        import uvicorn

        uvicorn.run(
            "pantheon_lab.web.app:create_app",
            factory=True,
            host=args.host,
            port=args.port,
            reload=args.reload,
        )
        return
