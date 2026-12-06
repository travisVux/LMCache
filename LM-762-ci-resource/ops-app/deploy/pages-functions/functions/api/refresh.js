// "Refresh data" on the web copy (round 3). Runs behind the password gate (_middleware.js).
// POST /api/refresh        -> queue one refresh request in KV (binding RD_CTL); the release PC picks it up (web_refresh.py)
// GET  /api/refresh        -> the last status the release PC wrote (queued / running / done / failed)
// The page never runs anything itself: the PC polls Cloudflare (outbound only), runs the 07:00 pipeline, deploys again.
const J = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });

export async function onRequestGet({ env }) {
  if (!env.RD_CTL) return J({ enabled: false });
  const [req, st] = await Promise.all([env.RD_CTL.get("request", "json"), env.RD_CTL.get("status", "json")]);
  return J({ enabled: true, queued: !!req, request: req, status: st });
}

export async function onRequestPost({ request, env }) {
  if (!env.RD_CTL) return J({ enabled: false }, 503);
  if (request.headers.get("X-Release-Desk") !== "refresh") return J({ error: "forbidden" }, 403);
  const o = request.headers.get("Origin");
  if (o && new URL(o).host !== new URL(request.url).host) return J({ error: "forbidden" }, 403);
  const st = await env.RD_CTL.get("status", "json");
  if (st && st.state === "running") return J({ queued: false, status: st }, 409);
  const req = await env.RD_CTL.get("request", "json");
  if (req) return J({ queued: true, request: req, status: st }, 202);
  // Cool-down (review S7, raised in round 5 F7): each run costs about 1,800 GitHub calls on one account (5,000 an hour)
  // and D1 writes; 4 runs within an hour used the quota up on 2026-12-03. Two clocks, the later one counts:
  //   * "accepted": written HERE each time a request is queued, so the limit holds whatever the release PC reports
  //     (status missing, expired, or in a state this code does not know);
  //   * the end of the last run (status done / failed, written by the release PC).
  const wait = cooldownLeft(st, await env.RD_CTL.get("accepted", "json"), Date.now());
  if (wait > 0) return J({ queued: false, status: st, retry_after_min: wait, cooldown_min: COOLDOWN_MIN }, 429);
  const r = { at: new Date().toISOString() };
  await env.RD_CTL.put("accepted", JSON.stringify(r), { expirationTtl: 86400 });
  await env.RD_CTL.put("request", JSON.stringify(r), { expirationTtl: 3600 });   // an hour without the PC = dropped
  return J({ queued: true, request: r, status: st }, 202);
}

const COOLDOWN_MIN = 60;

// Whole minutes until the next web request may be queued (0 = now).
function cooldownLeft(st, accepted, now) {
  const ended = st && (st.state === "done" || st.state === "failed") ? Date.parse(st.at) : NaN;
  const asked = accepted && accepted.at ? Date.parse(accepted.at) : NaN;
  const last = Math.max(Number.isFinite(ended) ? ended : -Infinity, Number.isFinite(asked) ? asked : -Infinity);
  if (!Number.isFinite(last) || last > now + 5 * 60000) return 0;   // no record, or a clock far in the future: do not lock the button
  return Math.max(0, Math.ceil(COOLDOWN_MIN - (now - last) / 60000));
}
