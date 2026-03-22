from __future__ import annotations

from pathlib import Path

# Canonical seed after `pantheon-lab reset-workspace` (edit here to change baseline).
MISSION_LOG = """# Mission Log

## Environment
- **Workspace**: This folder + `notes/`; agent tools read/write here.
- **Inbox** (when configured): `post_inbox` → `INBOUND_URL` with Bearer `INGEST_SECRET` from repo `.env`.

## Task
- Ground here and in `notes/`, do the work for the run, log what changed.
- Ping Eric via `post_inbox` only when it helps.

## Observations
_(agent fills this in)_

## History
- Seed from `pantheon-lab reset-workspace`.
"""

SYSTEM_UPDATE = """# System update

- Reset via `pantheon-lab reset-workspace`.
- **Env**: files under `workspace/`; optional HTTPS inbox via `.env` (`INBOUND_URL`, `INGEST_SECRET`).
"""

HELLO = """Workspace seed. Add notes or edit mission_log.md as you go.
"""

ALLOWED_RELATIVE = frozenset(
    {
        "mission_log.md",
        "notes/hello.txt",
        "notes/system_update.md",
    }
)


def reset_workspace(workspace: Path, *, dry_run: bool = False) -> tuple[list[str], list[str]]:
    """
    Write seed files and remove any other paths under ``workspace``.
    Returns ``(written, removed)`` relative path strings (posix).
    """
    root = workspace.resolve()
    notes = root / "notes"
    written: list[str] = []
    removed: list[str] = []

    seeds: list[tuple[Path, str]] = [
        (root / "mission_log.md", MISSION_LOG),
        (notes / "hello.txt", HELLO),
        (notes / "system_update.md", SYSTEM_UPDATE),
    ]

    for path, content in seeds:
        rel = path.relative_to(root).as_posix()
        if dry_run:
            written.append(rel)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
            written.append(rel)

    # Collect files to remove (anything not in the allowlist).
    to_unlink: list[Path] = []
    if root.is_dir():
        for p in root.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(root).as_posix()
            if rel not in ALLOWED_RELATIVE:
                to_unlink.append(p)

    for p in sorted(to_unlink, key=lambda x: len(x.parts), reverse=True):
        rel = p.relative_to(root).as_posix()
        if dry_run:
            removed.append(rel)
        else:
            p.unlink(missing_ok=True)
            removed.append(rel)

    # Drop stray empty dirs under workspace (e.g. old nested folders).
    if root.is_dir() and not dry_run:
        dirs = sorted(
            (p for p in root.rglob("*") if p.is_dir()),
            key=lambda x: len(x.parts),
            reverse=True,
        )
        for d in dirs:
            if d in (root, notes):
                continue
            try:
                d.rmdir()
            except OSError:
                pass

    return written, removed
