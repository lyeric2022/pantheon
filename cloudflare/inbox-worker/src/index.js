/**
 * Inbound webhook for agents: POST /ingest with Authorization: Bearer <INGEST_SECRET>.
 * Logs payload to Workers Logs; returns 202 + id. GET / health check.
 */
export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname === "/" && request.method === "GET") {
      return json({ ok: true, service: "pantheon-inbound", hint: "POST JSON to /ingest with Bearer token" });
    }

    if (url.pathname === "/ingest" && request.method === "POST") {
      const secret = env.INGEST_SECRET;
      if (!secret) {
        return text("INGEST_SECRET not configured (use: wrangler secret put INGEST_SECRET)", 500);
      }
      const auth = request.headers.get("Authorization") || "";
      if (auth !== `Bearer ${secret}`) {
        return text("unauthorized", 401);
      }

      const ct = request.headers.get("Content-Type") || "";
      let body;
      if (ct.includes("application/json")) {
        try {
          body = await request.json();
        } catch {
          return text("invalid json", 400);
        }
      } else {
        body = { text: await request.text() };
      }

      const id = crypto.randomUUID();
      const ts = new Date().toISOString();
      console.log(JSON.stringify({ type: "ingest", id, ts, body }));

      return json({ accepted: true, id, ts }, 202);
    }

    if (url.pathname === "/ingest" && request.method === "GET") {
      return text("Method Not Allowed — use POST", 405);
    }

    return text("not found", 404);
  },
};

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8" },
  });
}

function text(msg, status) {
  return new Response(msg, { status, headers: { "content-type": "text/plain; charset=utf-8" } });
}
