// Waitlist logic for "plothero for teams". Pure functions: the environment
// (D1 and rate limiter bindings) and the clock are injected so tests can fake them.

export const NOTICE_VERSION = "2026-11";
export const MAX_BODY_BYTES = 4096;
export const DAILY_WRITE_CAP = 500;
export const RETENTION_MONTHS = 12;
export const THANKS_PATH = "/waitlist-thanks/";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const CONTROL_RE = /[\u0000-\u001f\u007f]+/g;

const clean = (value) => String(value ?? "").replace(CONTROL_RE, " ").trim();

/** Parse a urlencoded body into plain fields. Unknown fields are ignored. */
export function parseForm(text) {
  const params = new URLSearchParams(text);
  return {
    email: clean(params.get("email")).toLowerCase(),
    company: clean(params.get("company")),
    use_case: clean(params.get("use_case")),
    consent: params.get("consent"),
    website: params.get("website") ?? "",
  };
}

/** Return the name of the first invalid field, or null when all are valid. */
export function validate(f) {
  if (f.email.length === 0 || f.email.length > 254 || !EMAIL_RE.test(f.email)) return "email";
  if (f.company.length < 1 || f.company.length > 100) return "company";
  if (f.use_case.length > 280) return "use_case";
  if (f.consent !== "on") return "consent";
  return null;
}

const MESSAGES = {
  400: "Please check the form: a valid work email, a company name and the consent box are required.",
  403: "This request was refused.",
  405: "This endpoint only accepts form submissions.",
  413: "The form is too large.",
  415: "This endpoint only accepts form submissions.",
  429: "Too many attempts. Please wait a minute and try again.",
  500: "Something went wrong. Please try again later.",
  503: "The waitlist is temporarily unavailable. Please try again tomorrow.",
};

/** Small HTML error page. Nothing from the request is echoed back. */
export function errorPage(status, back = "/teams/") {
  const html = `<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>plothero waitlist</title></head>
<body style="font-family:system-ui,sans-serif;max-width:32rem;margin:4rem auto;padding:0 1rem">
<h1>Could not join the waitlist</h1><p>${MESSAGES[status] ?? MESSAGES[500]}</p>
<p><a href="${back}">Back to the form</a></p></body></html>`;
  const headers = { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" };
  if (status === 405) headers.allow = "POST";
  return new Response(html, { status, headers });
}

function redirect(origin) {
  return new Response(null, { status: 303, headers: { location: new URL(THANKS_PATH, origin).href } });
}

/** Read the body as text, stopping once it exceeds `limit` bytes. Returns null when too large. */
async function readCapped(request, limit) {
  if (!request.body) return "";
  const reader = request.body.getReader();
  const chunks = [];
  let total = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    total += value.byteLength;
    if (total > limit) {
      await reader.cancel();
      return null;
    }
    chunks.push(value);
  }
  const all = new Uint8Array(total);
  let offset = 0;
  for (const c of chunks) {
    all.set(c, offset);
    offset += c.byteLength;
  }
  return new TextDecoder().decode(all);
}

/** Handle POST /api/waitlist. `now` is a Date. */
export async function handlePost(request, env, now = new Date()) {
  if (request.method !== "POST") return errorPage(405);
  const origin = new URL(request.url).origin;
  if (request.headers.get("origin") !== origin) return errorPage(403);
  const type = (request.headers.get("content-type") ?? "").split(";")[0].trim().toLowerCase();
  if (type !== "application/x-www-form-urlencoded") return errorPage(415);
  const declared = Number(request.headers.get("content-length") ?? 0);
  if (declared > MAX_BODY_BYTES) return errorPage(413);

  // The key is only used by the rate limiter; this code never stores it.
  const ip = request.headers.get("cf-connecting-ip") ?? "unknown";
  const { success } = await env.RATE_LIMITER.limit({ key: ip });
  if (!success) return errorPage(429);

  const text = await readCapped(request, MAX_BODY_BYTES);
  if (text === null) return errorPage(413);
  const fields = parseForm(text);

  // Honeypot: look like a success and store nothing.
  if (fields.website !== "") return redirect(origin);
  if (validate(fields) !== null) return errorPage(400);

  try {
    const since = new Date(now.getTime() - 24 * 3600 * 1000).toISOString();
    const row = await env.DB.prepare("SELECT COUNT(*) AS n FROM waitlist WHERE updated_at >= ?").bind(since).first();
    if (row.n >= DAILY_WRITE_CAP) return errorPage(503);

    const ts = now.toISOString();
    await env.DB.prepare(
      `INSERT INTO waitlist (email, company, use_case, consent_at, notice_version, created_at, updated_at)
       VALUES (?, ?, ?, ?, ?, ?, ?)
       ON CONFLICT(email) DO UPDATE SET company = excluded.company, use_case = excluded.use_case,
         consent_at = excluded.consent_at, notice_version = excluded.notice_version, updated_at = excluded.updated_at`,
    )
      .bind(fields.email, fields.company, fields.use_case || null, ts, NOTICE_VERSION, ts, ts)
      .run();
  } catch {
    return errorPage(500);
  }
  return redirect(origin);
}

/** Delete rows whose last consent is older than the retention period. Returns the cutoff. */
export async function cleanup(env, now = new Date()) {
  const cutoff = new Date(now.getTime());
  cutoff.setUTCMonth(cutoff.getUTCMonth() - RETENTION_MONTHS);
  const iso = cutoff.toISOString();
  await env.DB.prepare("DELETE FROM waitlist WHERE updated_at < ?").bind(iso).run();
  return iso;
}
