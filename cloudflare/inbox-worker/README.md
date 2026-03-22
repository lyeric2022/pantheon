# `pantheon-inbound` — Cloudflare Worker

Small **HTTPS inbound** endpoint for your agent or shell scripts: **`POST /ingest`** with a **Bearer secret**. Payloads are recorded in **Workers Logs** (Observability) in the dashboard.

Your live URL is on the Worker **Overview** tab: `https://pantheon-inbound.<your-subdomain>.workers.dev`.

## One-time setup

```bash
cd cloudflare/inbox-worker
npm install
npx wrangler login
npx wrangler secret put INGEST_SECRET
# paste a long random string when prompted
npx wrangler deploy
```

This updates the existing Worker named **`pantheon-inbound`** (same name as in `wrangler.toml`).

## Try it

```bash
export URL="https://pantheon-inbound.<your-subdomain>.workers.dev"
export INGEST_SECRET="your-secret"

curl -sS "$URL/"
curl -sS -X POST "$URL/ingest" \
  -H "Authorization: Bearer $INGEST_SECRET" \
  -H "Content-Type: application/json" \
  -d '{"from":"agent","text":"hello"}'
```

Then open **Workers → pantheon-inbound → Observability** (or **Logs**) to see the `ingest` line.

## Local dev

```bash
npx wrangler dev
```

For local requests, put `INGEST_SECRET` in a `.dev.vars` file (gitignored):

```
INGEST_SECRET=dev-secret-here
```

## Security

- Do **not** commit `INGEST_SECRET` or `.dev.vars`.
- Rotate the secret if it leaks; set again with `wrangler secret put INGEST_SECRET`.
