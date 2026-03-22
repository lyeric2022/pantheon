from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import httpx

from pantheon_lab.paths import resolve_under_root

# First executable token must be in this set (lab safety, not a security boundary).
ALLOWED_BINARIES = frozenset({"ls", "pwd", "echo", "cat", "mkdir", "python3"})

_RUN_SHELL_OUTPUT_LIMIT = 250_000
_RUN_SHELL_TIMEOUT_DEFAULT = 120
_RUN_SHELL_TIMEOUT_MAX = 900

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "list_dir",
            "description": "List files and directories at a path relative to the workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative path; use '.' for workspace root.",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a UTF-8 text file under the workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative file path."},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write UTF-8 text to a file under the workspace (creates parent dirs).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "append_file",
            "description": (
                "Append UTF-8 text to a file under the workspace (creates the file and parent dirs if needed). "
                "Use for logs, journals, or growing markdown without rewriting the whole file."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative file path."},
                    "content": {"type": "string", "description": "Text to append as-is (no automatic newline)."},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_shell",
            "description": (
                "Run an arbitrary shell command string with pipes, redirection, git, npm, curl, etc. "
                "Initial working directory is the workspace root; the command may cd elsewhere on the machine. "
                "Returns stdout/stderr (truncated if huge). Set PANTHEON_DISABLE_RUN_SHELL=1 to disable this tool."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "Full shell snippet, e.g. \"git status\", \"find . -name '*.md'\", \"npm test\".",
                    },
                    "timeout_seconds": {
                        "type": "integer",
                        "description": f"Optional timeout (default {_RUN_SHELL_TIMEOUT_DEFAULT}s, max {_RUN_SHELL_TIMEOUT_MAX}s).",
                    },
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": (
                "Legacy: argv-only subprocess with a tiny allowlist (no pipes). Prefer run_shell for real CLI work."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "argv": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Executable and arguments, e.g. [\"ls\", \"-la\", \".\"]",
                    }
                },
                "required": ["argv"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "post_inbox",
            "description": (
                "Send a short message to the human via the configured inbound HTTPS endpoint "
                "(Cloudflare Worker /ingest). Requires INBOUND_URL and INGEST_SECRET in the environment."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Message body for the human."},
                    "subject": {
                        "type": "string",
                        "description": "Short label e.g. agent, status, alert.",
                    },
                },
                "required": ["text"],
            },
        },
    },
]


class ToolRuntime:
    def __init__(self, workspace: Path) -> None:
        self.workspace = workspace.resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)

    def execute(self, name: str, arguments: dict[str, Any]) -> str:
        if name == "list_dir":
            rel = str(arguments.get("path", "."))
            try:
                target = resolve_under_root(self.workspace, rel)
            except ValueError:
                return json.dumps(
                    {
                        "error": "path_escapes_workspace",
                        "path": rel,
                        "hint": "Stay under the workspace root; do not use .. to reach parent dirs.",
                    }
                )
            if not target.exists():
                return json.dumps({"error": "not_found", "path": rel})
            if target.is_dir():
                names = sorted(p.name for p in target.iterdir())
                return json.dumps({"path": rel, "entries": names})
            return json.dumps({"error": "not_a_directory", "path": rel})

        if name == "read_file":
            rel = str(arguments["path"])
            try:
                path = resolve_under_root(self.workspace, rel)
            except ValueError:
                return json.dumps(
                    {
                        "error": "path_escapes_workspace",
                        "path": rel,
                        "hint": "Use list_dir/read_file only inside the workspace; use run_shell to read outside paths.",
                    }
                )
            if not path.is_file():
                return json.dumps({"error": "not_a_file", "path": rel})
            return path.read_text(encoding="utf-8", errors="replace")

        if name == "write_file":
            rel = str(arguments["path"])
            content = str(arguments["content"])
            try:
                path = resolve_under_root(self.workspace, rel)
            except ValueError:
                return json.dumps(
                    {"error": "path_escapes_workspace", "path": rel, "hint": "Paths must stay inside the workspace."}
                )
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            return json.dumps({"ok": True, "path": rel, "bytes": len(content.encode("utf-8"))})

        if name == "append_file":
            rel = str(arguments["path"])
            content = str(arguments["content"])
            try:
                path = resolve_under_root(self.workspace, rel)
            except ValueError:
                return json.dumps(
                    {"error": "path_escapes_workspace", "path": rel, "hint": "Paths must stay inside the workspace."}
                )
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as fh:
                fh.write(content)
            return json.dumps(
                {"ok": True, "path": rel, "appended_bytes": len(content.encode("utf-8"))}
            )

        if name == "run_shell":
            flag = os.environ.get("PANTHEON_DISABLE_RUN_SHELL", "").strip().lower()
            if flag in ("1", "true", "yes", "on"):
                return json.dumps(
                    {
                        "error": "run_shell_disabled",
                        "hint": "Unset PANTHEON_DISABLE_RUN_SHELL or set it to 0 to allow full shell access.",
                    }
                )
            cmd = str(arguments.get("command", "")).strip()
            if not cmd:
                return json.dumps({"error": "empty_command"})
            raw_timeout = arguments.get("timeout_seconds", _RUN_SHELL_TIMEOUT_DEFAULT)
            try:
                timeout = int(raw_timeout)
            except (TypeError, ValueError):
                timeout = _RUN_SHELL_TIMEOUT_DEFAULT
            timeout = max(1, min(timeout, _RUN_SHELL_TIMEOUT_MAX))
            try:
                if os.name == "nt":
                    proc = subprocess.run(
                        ["cmd.exe", "/c", cmd],
                        cwd=self.workspace,
                        capture_output=True,
                        text=True,
                        timeout=timeout,
                        check=False,
                    )
                else:
                    proc = subprocess.run(
                        ["/bin/sh", "-c", cmd],
                        cwd=self.workspace,
                        capture_output=True,
                        text=True,
                        timeout=timeout,
                        check=False,
                    )
            except subprocess.TimeoutExpired:
                return json.dumps({"error": "timeout", "timeout_seconds": timeout})
            lim = _RUN_SHELL_OUTPUT_LIMIT
            out = proc.stdout or ""
            err = proc.stderr or ""
            return json.dumps(
                {
                    "command": cmd,
                    "returncode": proc.returncode,
                    "stdout": out[-lim:],
                    "stderr": err[-lim:],
                    "stdout_truncated": len(out) > lim,
                    "stderr_truncated": len(err) > lim,
                }
            )

        if name == "post_inbox":
            url = os.environ.get("INBOUND_URL", "").strip()
            secret = os.environ.get("INGEST_SECRET", "").strip()
            if not url or not secret:
                return json.dumps(
                    {
                        "error": "inbound_not_configured",
                        "hint": "Set INBOUND_URL (e.g. https://….workers.dev/ingest) and INGEST_SECRET",
                    }
                )
            text = str(arguments.get("text", ""))
            subject = str(arguments.get("subject", "agent"))
            payload = {"text": text, "subject": subject, "via": "pantheon_lab"}
            try:
                with httpx.Client(timeout=45.0) as client:
                    r = client.post(
                        url,
                        headers={
                            "Authorization": f"Bearer {secret}",
                            "Content-Type": "application/json",
                        },
                        json=payload,
                    )
            except httpx.RequestError as exc:
                return json.dumps({"error": "request_failed", "detail": str(exc)})
            try:
                body = r.text[:4000]
            except Exception:
                body = ""
            return json.dumps(
                {
                    "ok": r.is_success,
                    "status_code": r.status_code,
                    "response_preview": body,
                }
            )

        if name == "run_command":
            argv = arguments.get("argv")
            if not isinstance(argv, list) or not argv or not all(isinstance(x, str) for x in argv):
                return json.dumps({"error": "invalid_argv"})
            binary = argv[0]
            if binary not in ALLOWED_BINARIES:
                return json.dumps({"error": "binary_not_allowed", "binary": binary})
            try:
                proc = subprocess.run(
                    argv,
                    cwd=self.workspace,
                    capture_output=True,
                    text=True,
                    timeout=60,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                return json.dumps({"error": "timeout"})
            return json.dumps(
                {
                    "argv": argv,
                    "returncode": proc.returncode,
                    "stdout": proc.stdout[-8000:],
                    "stderr": proc.stderr[-8000:],
                }
            )

        return json.dumps({"error": "unknown_tool", "name": name})
