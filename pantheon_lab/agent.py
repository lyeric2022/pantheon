from __future__ import annotations

import json
import os
from collections.abc import Callable
from typing import Any

from pantheon_lab.llm import LLMClient, ChatCompletionsClient, message_from_completion, summarize_tool_calls, tools_for_request
from pantheon_lab.store import Store
from pantheon_lab.tools import ToolRuntime


def _preview(text: str, max_len: int = 4000) -> str:
    text = text or ""
    return text if len(text) <= max_len else text[:max_len] + "…"


def run_agent_loop(
    *,
    goal: str,
    workspace: ToolRuntime,
    store: Store,
    max_steps: int = 12,
    client: LLMClient | None = None,
    personality: str | None = None,
    on_event: Callable[[dict[str, Any]], None] | None = None,
) -> str:
    if client is None:
        client = ChatCompletionsClient.from_env()

    def emit(event: dict[str, Any]) -> None:
        if on_event:
            on_event(event)

    system = (
        "You are an agent with filesystem tools rooted at a workspace directory "
        "(list_dir, read_file, write_file, append_file). "
        "For arbitrary shell (git, npm, pipes, find, curl, etc.) use run_shell; it starts in the workspace cwd "
        "but the command can cd elsewhere on the host—only use on trusted machines. "
        "Prefer small steps. When done, reply with a short final summary and stop calling tools."
    )
    if personality and personality.strip():
        system += "\n\nPersonality and extra instructions:\n" + personality.strip()
    if os.environ.get("INBOUND_URL", "").strip() and os.environ.get("INGEST_SECRET", "").strip():
        system += (
            "\n\nYou can notify the human over HTTPS using the post_inbox tool "
            "(brief status or results). Use it when appropriate for the goal."
        )

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system},
        {"role": "user", "content": goal},
    ]
    tools = tools_for_request()

    store.log("user", "goal", {"text": goal})
    emit({"type": "start", "goal": goal, "personality": (personality or "").strip()})

    try:
        for step in range(max_steps):
            data = client.chat(messages, tools=tools)
            msg = message_from_completion(data)
            store.log("assistant", "raw", {"step": step, "message": msg})

            tc_list = summarize_tool_calls(msg)
            emit(
                {
                    "type": "llm_message",
                    "step": step,
                    "content": _preview((msg.get("content") or "").strip()),
                    "tool_calls": tc_list,
                }
            )

            if not tc_list:
                text = (msg.get("content") or "").strip()
                store.log("assistant", "final", {"step": step, "text": text})
                emit({"type": "final", "step": step, "text": text})
                return text or "(no content)"

            messages.append(msg)
            for tc in tc_list:
                name = tc["name"]
                args = tc["arguments"]
                result = workspace.execute(name, args if isinstance(args, dict) else {})
                store.log("tool", "result", {"step": step, "name": name, "arguments": args, "result": result})
                emit(
                    {
                        "type": "tool_result",
                        "step": step,
                        "name": name,
                        "arguments": args,
                        "result": _preview(result if isinstance(result, str) else json.dumps(result)),
                    }
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": result if isinstance(result, str) else json.dumps(result),
                    }
                )

        store.log("system", "abort", {"reason": "max_steps", "max_steps": max_steps})
        emit({"type": "abort", "reason": "max_steps", "max_steps": max_steps})
        return f"Stopped after {max_steps} steps (max_steps)."
    except Exception as exc:  # noqa: BLE001 — return to caller and UI
        store.log("system", "error", {"message": str(exc)})
        emit({"type": "error", "message": str(exc)})
        return f"Error: {exc}"
