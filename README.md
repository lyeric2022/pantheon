# Pantheon workspace

- **[pantheon-like-ai-environments.md](pantheon-like-ai-environments.md)** — Concept map: *Pantheon*-style uploaded intelligence vs. real agent architecture.  
- **[resources.md](resources.md)** — Curated **videos and readings** (fiction, philosophy, papers, docs).  
- **`pantheon_lab`** — Minimal **persistent agent lab**: bounded filesystem tools, SQLite episode log, and a **provider-agnostic** chat loop (any **OpenAI-compatible** `POST …/chat/completions` endpoint, including **Google Gemini**).
- **`cloudflare/inbox-worker`** — **Cloudflare Worker** `pantheon-inbound`: authenticated **`POST /ingest`** for agent → you messaging (see that folder’s README).

## Cloudflare inbound (`pantheon-inbound`)

If you created the Worker in the dashboard, deploy **this repo’s code** over it:

```bash
cd cloudflare/inbox-worker
npm install
npx wrangler login
npx wrangler secret put INGEST_SECRET
npx wrangler deploy
```

Details and `curl` examples: **[cloudflare/inbox-worker/README.md](cloudflare/inbox-worker/README.md)**.

## Quick start (`pantheon_lab`)

```bash
cd /Users/lyyeric/pantheon
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

### Demo (no API key)

Runs a canned sequence of tool calls to show persistence and logging:

```bash
pantheon-lab demo --workspace ./workspace
# or: python -m pantheon_lab demo --workspace ./workspace
```

### Reset workspace

Restore `workspace/` to the canonical seed (`mission_log.md`, `notes/hello.txt`, `notes/system_update.md`) and **delete any other files** under that directory (agent artifacts, extra notes, etc.):

```bash
pantheon-lab reset-workspace
# preview: pantheon-lab reset-workspace --dry-run
```

Edit the seed text in [`pantheon_lab/workspace_reset.py`](pantheon_lab/workspace_reset.py) if you want a different default baseline.

### Agent loop (requires API key + endpoint)

The client speaks **OpenAI-style Chat Completions** over HTTP. Configure with **generic** env vars (see [`.env.example`](.env.example)):

| Variable | Purpose |
|----------|---------|
| `LLM_API_KEY` | Secret (preferred). Also accepts `GOOGLE_API_KEY`, `GEMINI_API_KEY`, or `OPENAI_API_KEY` if `LLM_API_KEY` is unset. |
| `LLM_PROVIDER` | Optional preset: `google` or `openai` (sets base URL + default model). |
| `LLM_BASE_URL` | Optional explicit base **before** `/chat/completions` (overrides preset if set). |
| `LLM_MODEL` | Model id (e.g. `gpt-5.4-mini`, `gemini-3-flash-preview`, `gemini-2.5-flash`). |

**Google AI Studio (Gemini)** — use the OpenAI-compatible base and your Google API key:

```bash
export LLM_API_KEY="your-google-ai-studio-key"
export LLM_PROVIDER=google
# optional: export LLM_MODEL=gemini-3-flash-preview
pantheon-lab run --workspace ./workspace --goal "List the workspace, then write notes/hello.txt with one sentence about persistence."
```

**OpenAI** (or any other compatible gateway): set `LLM_PROVIDER=openai` or set `LLM_BASE_URL` yourself.

CLI overrides: `pantheon-lab run --provider google --model gemini-3-flash-preview --goal "..."`.

**Security:** Do not commit real keys. If a key was ever pasted into chat or committed, **rotate it** in the provider console.

Logs and state live under `./data/` (SQLite) next to the package root when run from this repo, or set `--data-dir`.

On startup, `pantheon-lab` loads **`.env`** from this repo’s root (next to `pyproject.toml`), then **`.env`** in the current working directory (cwd wins on duplicate keys). Values already set in your shell are never overwritten — **except** in **`pantheon-lab ui`**, which reapplies **`LLM_*`** (and related API keys) from `.env` so a stale `export LLM_PROVIDER=google` cannot override your repo config.

If the dashboard still shows **`___INJECT___`** in the text boxes, hard-refresh the page; the UI also calls **`GET /api/ui-defaults`** on load to repair placeholders.

### Web UI (FastAPI + SSE)

```bash
pantheon-lab ui
# open http://127.0.0.1:8765  (always use this URL — opening dashboard.html as a file leaves ___INJECT___ placeholders)
```

Shows **live** `llm_message` and `tool_result` events. The UI ships with a **hardcoded default** `INBOUND_URL` in [`pantheon_lab/web/app.py`](pantheon_lab/web/app.py) (override via `.env`). You must set **`INGEST_SECRET`** in the repo `.env` to the **exact** value from `npx wrangler secret put INGEST_SECRET` in `cloudflare/inbox-worker/` so **`post_inbox`** can authenticate. On startup, `apply_repo_ingest_secret_override()` loads it (repo `.env` wins over cwd) into the worker process—restart **`pantheon-lab ui`** after changing it.

## Safety

This is a **local lab**, not production isolation. **File tools** (`list_dir`, `read_file`, `write_file`, `append_file`) stay under the configured `--workspace` after path resolution.

**`run_shell`** runs a real shell (`/bin/sh -c` on Unix, `cmd /c` on Windows) with **initial cwd = workspace**. The command can **`cd` anywhere** and run **pipelines, package managers, git**, etc.—equivalent to your user on that machine. Disable it with **`PANTHEON_DISABLE_RUN_SHELL=1`** in the environment (e.g. shared servers). **`run_command`** remains a tiny argv-only allowlist for legacy demos.

The **`ui`** server has **no built-in auth**; keep `--host 127.0.0.1` (default) unless you know what you are doing.

## License

MIT — see [LICENSE](LICENSE).
