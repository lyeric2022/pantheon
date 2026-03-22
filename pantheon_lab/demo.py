from __future__ import annotations

import json

from pantheon_lab.store import Store
from pantheon_lab.tools import ToolRuntime


def run_demo(*, workspace: ToolRuntime, store: Store) -> None:
    """Deterministic tool sequence — no network, shows persistence + logging."""
    steps = [
        ("list_dir", {"path": "."}),
        (
            "write_file",
            {
                "path": "notes/hello.txt",
                "content": "Persistence is engineered: filesystem + log, not magic substrate.\n",
            },
        ),
        ("read_file", {"path": "notes/hello.txt"}),
        ("run_command", {"argv": ["ls", "-la", "notes"]}),
    ]
    store.log("user", "goal", {"text": "[demo] seeded run without LLM"})
    for i, (name, args) in enumerate(steps):
        out = workspace.execute(name, args)
        store.log("tool", "result", {"step": i, "name": name, "arguments": args, "result": out})
    store.log("assistant", "final", {"text": "Demo complete. Check workspace/notes and the SQLite log."})
    print(json.dumps({"ok": True, "steps": len(steps)}, indent=2))
