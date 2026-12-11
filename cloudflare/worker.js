const json = (data, status = 200) => new Response(JSON.stringify(data), {
  status,
  headers: {
    "content-type": "application/json; charset=utf-8",
    "cache-control": "no-store",
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer"
  }
});

function authorized(request, secret) {
  const header = request.headers.get("authorization") || "";
  const supplied = header.startsWith("Bearer ") ? header.slice(7) : "";
  if (!secret || supplied.length !== secret.length) return false;
  let diff = 0;
  for (let i = 0; i < secret.length; i++) diff |= supplied.charCodeAt(i) ^ secret.charCodeAt(i);
  return diff === 0;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/health" && request.method === "GET") {
      return json({ service: "SELFIX Cloud API", status: "ok", region: "eu" });
    }
    if (!["/v1/heartbeat", "/v1/status"].includes(url.pathname)) {
      return json({ error: "not_found" }, 404);
    }
    if (!authorized(request, env.SELFIX_API_TOKEN)) {
      return json({ error: "unauthorized" }, 401);
    }
    if (url.pathname === "/v1/heartbeat") {
      if (request.method !== "POST") return json({ error: "method_not_allowed" }, 405);
      const length = Number(request.headers.get("content-length") || 0);
      if (length > 2048) return json({ error: "payload_too_large" }, 413);
      let body;
      try { body = await request.json(); } catch { return json({ error: "invalid_json" }, 400); }
      const version = typeof body.version === "string" ? body.version.slice(0, 40) : "unknown";
      const state = ["online", "degraded"].includes(body.state) ? body.state : "online";
      const now = new Date().toISOString();
      await env.DB.prepare(
        "INSERT INTO selfix_instances (id, version, state, last_seen) VALUES ('primary', ?, ?, ?) ON CONFLICT(id) DO UPDATE SET version=excluded.version, state=excluded.state, last_seen=excluded.last_seen"
      ).bind(version, state, now).run();
      return json({ ok: true, last_seen: now });
    }
    if (request.method !== "GET") return json({ error: "method_not_allowed" }, 405);
    const row = await env.DB.prepare(
      "SELECT version, state, last_seen, created_at FROM selfix_instances WHERE id = 'primary' LIMIT 1"
    ).first();
    if (!row) return json({ connected: false, state: "offline" });
    const ageMs = Date.now() - Date.parse(row.last_seen);
    const connected = Number.isFinite(ageMs) && ageMs >= 0 && ageMs <= 120000;
    return json({ connected, ...row, state: connected ? row.state : "offline" });
  }
};
