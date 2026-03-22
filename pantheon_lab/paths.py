from __future__ import annotations

import os
from pathlib import Path


def package_root() -> Path:
    """Directory containing the `pantheon_lab` package (repo root when installed editable from this tree)."""
    return Path(__file__).resolve().parent.parent


def load_env_files() -> None:
    """
    Load environment variables from `.env` files without extra dependencies.
    Merges package-root `.env` then cwd `.env` (cwd wins on duplicate keys).
    Never overwrites keys already set in the process environment.
    """
    merged: dict[str, str] = {}
    for path in (package_root() / ".env", Path.cwd() / ".env"):
        merged.update(_parse_env_file(path))
    for key, val in merged.items():
        v = (val or "").strip()
        if not v:
            continue
        os.environ.setdefault(key, v)


# Keys where repo `.env` should win over stale shell exports (common when switching providers).
_LLM_DOTENV_KEYS = frozenset(
    {
        "LLM_PROVIDER",
        "LLM_API_KEY",
        "LLM_MODEL",
        "LLM_BASE_URL",
        "OPENAI_API_KEY",
        "GOOGLE_API_KEY",
        "GEMINI_API_KEY",
    }
)

# Secret key env vars: prefer the **package repo** `.env` when non-empty so a bogus
# `GOOGLE_API_KEY` in `~/.env` (cwd) cannot override the real project key when you
# start `pantheon-lab ui` from outside the repo.
_REPO_FIRST_SECRET_KEYS = frozenset(
    {"GOOGLE_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY", "LLM_API_KEY"},
)


def apply_repo_dotenv_llm_overrides() -> None:
    """
    Force LLM-related vars from `.env` files (package root + cwd).

    - **API keys** (`GOOGLE_API_KEY`, etc.): ``repo_val or cwd_val`` — project `.env` wins.
    - **Other** (`LLM_PROVIDER`, `LLM_MODEL`, …): ``cwd_val or repo_val`` — cwd can override.
    - Empty values in either file never wipe a non-empty value from the other (handled by ``or``).
    """
    repo_m = _parse_env_file(package_root() / ".env")
    cwd_m = _parse_env_file(Path.cwd() / ".env")
    for key in _LLM_DOTENV_KEYS:
        cwd_val = cwd_m.get(key, "").strip()
        repo_val = repo_m.get(key, "").strip()
        if key in _REPO_FIRST_SECRET_KEYS:
            val = repo_val or cwd_val
        else:
            val = cwd_val or repo_val
        if val:
            os.environ[key] = val


def apply_repo_ingest_secret_override() -> None:
    """
    Force ``INGEST_SECRET`` from repo `.env` first, then cwd (repo wins when both set).

    Ensures ``post_inbox`` sees the Worker Bearer token even when a shell export is stale or missing.
    """
    repo_m = _parse_env_file(package_root() / ".env")
    cwd_m = _parse_env_file(Path.cwd() / ".env")
    val = repo_m.get("INGEST_SECRET", "").strip() or cwd_m.get("INGEST_SECRET", "").strip()
    if val:
        os.environ["INGEST_SECRET"] = val


def _parse_env_file(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.is_file():
        return out
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return out
    for line in text.splitlines():
        raw = line.strip()
        if not raw or raw.startswith("#"):
            continue
        if raw.startswith("export "):
            raw = raw[7:].strip()
        if "=" not in raw:
            continue
        key, _, val = raw.partition("=")
        key = key.strip()
        if not key:
            continue
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        out[key] = val
    return out


def resolve_under_root(root: Path, user_path: str) -> Path:
    """Resolve user_path under root; raise ValueError if path escapes."""
    root = root.resolve()
    candidate = (root / user_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("Path escapes workspace") from exc
    return candidate


def default_data_dir() -> Path:
    env = os.environ.get("PANTHEON_DATA_DIR")
    if env:
        return Path(env).expanduser().resolve()
    return Path.cwd() / "data"
