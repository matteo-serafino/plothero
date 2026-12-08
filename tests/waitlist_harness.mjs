// Runs the waitlist Worker against a fake D1 backed by node:sqlite and the
// real migration. Prints one JSON array of {name, ok, error} to stdout.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import worker from "../worker/index.mjs";
import { DAILY_WRITE_CAP, cleanup } from "../worker/waitlist.mjs";

const MIGRATION = readFileSync(new URL("../worker/migrations/0001_waitlist.sql", import.meta.url), "utf8");
const ORIGIN = "https://plothero.example";

function makeEnv({ allow = true } = {}) {
  const db = new DatabaseSync(":memory:");
  db.exec(MIGRATION);
  const calls = [];
  const DB = {
    prepare(sql) {
      const stmt = db.prepare(sql);
      return {
        bind(...args) {
          return {
            run: async () => ({ success: true, meta: stmt.run(...args) }),
            first: async () => stmt.get(...args) ?? null,
          };
        },
      };
    },
  };
  const RATE_LIMITER = {
    limit: async (opts) => {
      calls.push(opts);
      return { success: allow };
    },
  };
  return { env: { DB, RATE_LIMITER }, db, calls };
}

const VALID = { email: "Ada@Example.com", company: "Analytical", use_case: "50 MHz logs", consent: "on" };

function post(fields, { origin = ORIGIN, type = "application/x-www-form-urlencoded", body } = {}) {
  const headers = { "content-type": type, "cf-connecting-ip": "203.0.113.7" };
  if (origin !== null) headers.origin = origin;
  return new Request(`${ORIGIN}/api/waitlist`, {
    method: "POST",
    headers,
    body: body ?? new URLSearchParams(fields).toString(),
  });
}

const rows = (db) => db.prepare("SELECT * FROM waitlist ORDER BY id").all();

const cases = {
  async valid_post_redirects_and_stores() {
    const { env, db } = makeEnv();
    const res = await worker.fetch(post(VALID), env);
    assert.equal(res.status, 303);
    assert.equal(res.headers.get("location"), `${ORIGIN}/waitlist-thanks/`);
    const [row] = rows(db);
    assert.equal(row.email, "ada@example.com");
    assert.equal(row.company, "Analytical");
    assert.equal(row.use_case, "50 MHz logs");
    assert.equal(row.notice_version, "2026-11");
    assert.deepEqual(Object.keys(row).sort(), [
      "company", "consent_at", "created_at", "email", "id", "notice_version", "updated_at", "use_case",
    ]);
  },
  async optional_use_case_is_null() {
    const { env, db } = makeEnv();
    const res = await worker.fetch(post({ ...VALID, use_case: "" }), env);
    assert.equal(res.status, 303);
    assert.equal(rows(db)[0].use_case, null);
  },
  async duplicate_email_upserts_keeping_created_at() {
    const { env, db } = makeEnv();
    const first = await worker.fetch(post(VALID), env);
    const created = rows(db)[0].created_at;
    await new Promise((r) => setTimeout(r, 5));
    const second = await worker.fetch(post({ ...VALID, email: "  ADA@example.com ", company: "New Co" }), env);
    assert.equal(first.status, 303);
    assert.equal(second.status, 303);
    assert.equal(second.headers.get("location"), first.headers.get("location"));
    const all = rows(db);
    assert.equal(all.length, 1);
    assert.equal(all[0].company, "New Co");
    assert.equal(all[0].created_at, created);
    assert.ok(all[0].updated_at > created);
  },
  async honeypot_redirects_and_stores_nothing() {
    const { env, db } = makeEnv();
    const res = await worker.fetch(post({ ...VALID, website: "http://spam" }), env);
    assert.equal(res.status, 303);
    assert.equal(rows(db).length, 0);
  },
  async missing_consent_is_400() {
    const { env, db } = makeEnv();
    const res = await worker.fetch(post({ ...VALID, consent: "" }), env);
    assert.equal(res.status, 400);
    assert.equal(rows(db).length, 0);
  },
  async bad_emails_are_400() {
    const { env, db } = makeEnv();
    for (const email of ["", "nope", "a@b", "a@@b.com", "a b@c.com", `${"a".repeat(250)}@b.com`]) {
      const res = await worker.fetch(post({ ...VALID, email }), env);
      assert.equal(res.status, 400, `email ${email.slice(0, 20)}`);
    }
    assert.equal(rows(db).length, 0);
  },
  async long_or_empty_fields_are_400() {
    const { env } = makeEnv();
    assert.equal((await worker.fetch(post({ ...VALID, company: "" }), env)).status, 400);
    assert.equal((await worker.fetch(post({ ...VALID, company: "c".repeat(101) }), env)).status, 400);
    assert.equal((await worker.fetch(post({ ...VALID, use_case: "u".repeat(281) }), env)).status, 400);
    assert.equal((await worker.fetch(post({ ...VALID, use_case: "u".repeat(280) }), env)).status, 303);
  },
  async control_characters_are_stripped() {
    const { env, db } = makeEnv();
    await worker.fetch(post({ ...VALID, company: "Ana\u0000lytical\u0007", use_case: "a\r\nb" }), env);
    const [row] = rows(db);
    assert.equal(row.company, "Ana lytical");
    assert.equal(row.use_case, "a b");
  },
  async sql_injection_is_stored_as_text() {
    const { env, db } = makeEnv();
    await worker.fetch(post({ ...VALID, company: "x'); DROP TABLE waitlist;--" }), env);
    assert.equal(rows(db)[0].company, "x'); DROP TABLE waitlist;--");
  },
  async wrong_origin_is_403() {
    const { env, db, calls } = makeEnv();
    assert.equal((await worker.fetch(post(VALID, { origin: "https://evil.example" }), env)).status, 403);
    assert.equal((await worker.fetch(post(VALID, { origin: null }), env)).status, 403);
    assert.equal(rows(db).length, 0);
    assert.equal(calls.length, 0);
  },
  async wrong_content_type_is_415() {
    const { env } = makeEnv();
    const res = await worker.fetch(post(null, { type: "application/json", body: "{}" }), env);
    assert.equal(res.status, 415);
  },
  async oversized_body_is_413() {
    const { env, db } = makeEnv();
    const big = new URLSearchParams({ ...VALID, use_case: "x".repeat(5000) }).toString();
    const res = await worker.fetch(post(null, { body: big }), env);
    assert.equal(res.status, 413);
    assert.equal(rows(db).length, 0);
  },
  async chunked_body_is_capped_while_streaming() {
    const { env, db } = makeEnv();
    let pulled = 0;
    const stream = new ReadableStream({
      pull(controller) {
        pulled += 1;
        controller.enqueue(new TextEncoder().encode("x".repeat(1024)));
        if (pulled > 1000) controller.close();
      },
    });
    const req = new Request(`${ORIGIN}/api/waitlist`, {
      method: "POST",
      headers: { "content-type": "application/x-www-form-urlencoded", origin: ORIGIN },
      body: stream,
      duplex: "half",
    });
    assert.equal((await worker.fetch(req, env)).status, 413);
    assert.ok(pulled < 20, `read ${pulled} chunks`);
    assert.equal(rows(db).length, 0);
  },
  async non_post_is_405() {
    const { env } = makeEnv();
    const res = await worker.fetch(new Request(`${ORIGIN}/api/waitlist`), env);
    assert.equal(res.status, 405);
    assert.equal(res.headers.get("allow"), "POST");
  },
  async unknown_path_is_404() {
    const { env } = makeEnv();
    assert.equal((await worker.fetch(new Request(`${ORIGIN}/api/other`), env)).status, 404);
  },
  async rate_limited_is_429_and_key_is_not_stored() {
    const { env, db } = makeEnv({ allow: false });
    assert.equal((await worker.fetch(post(VALID), env)).status, 429);
    assert.equal(rows(db).length, 0);
    const ok = makeEnv();
    await worker.fetch(post(VALID), ok.env);
    assert.deepEqual(ok.calls, [{ key: "203.0.113.7" }]);
    assert.ok(!JSON.stringify(rows(ok.db)).includes("203.0.113.7"));
  },
  async daily_cap_is_503() {
    const { env, db } = makeEnv();
    const ts = new Date().toISOString();
    const ins = db.prepare("INSERT INTO waitlist VALUES (NULL, ?, 'c', NULL, ?, 'v', ?, ?)");
    for (let i = 0; i < DAILY_WRITE_CAP; i++) ins.run(`u${i}@example.com`, ts, ts, ts);
    assert.equal((await worker.fetch(post(VALID), env)).status, 503);
    assert.equal(rows(db).length, DAILY_WRITE_CAP);
  },
  async database_error_is_500() {
    const { env, db } = makeEnv();
    db.exec("DROP TABLE waitlist");
    assert.equal((await worker.fetch(post(VALID), env)).status, 500);
  },
  async cleanup_boundary_at_twelve_months() {
    const { env, db } = makeEnv();
    // One fixed clock: the same `now` builds the rows and drives cleanup.
    const now = new Date("2026-12-08T12:00:00.000Z");
    const cutoff = new Date(now.getTime());
    cutoff.setUTCMonth(cutoff.getUTCMonth() - 12);
    const at = (ms) => new Date(cutoff.getTime() + ms).toISOString();
    const ins = db.prepare("INSERT INTO waitlist VALUES (NULL, ?, 'c', NULL, ?, 'v', ?, ?)");
    for (const [email, ts] of [["old@x.com", at(-1000)], ["edge@x.com", at(0)], ["new@x.com", at(1000)]]) {
      ins.run(email, ts, ts, ts);
    }
    await cleanup(env, now);
    assert.deepEqual(rows(db).map((r) => r.email), ["edge@x.com", "new@x.com"]);
  },
  async scheduled_runs_cleanup() {
    const { env, db } = makeEnv();
    const now = new Date();
    const old = new Date(now.getTime());
    old.setUTCFullYear(old.getUTCFullYear() - 2);
    const ins = db.prepare("INSERT INTO waitlist VALUES (NULL, ?, 'c', NULL, ?, 'v', ?, ?)");
    for (const [email, d] of [["old@x.com", old], ["new@x.com", now]]) {
      const ts = d.toISOString();
      ins.run(email, ts, ts, ts);
    }
    await worker.scheduled({}, env);
    assert.deepEqual(rows(db).map((r) => r.email), ["new@x.com"]);
  },
};

const results = [];
for (const [name, fn] of Object.entries(cases)) {
  try {
    await fn();
    results.push({ name, ok: true });
  } catch (error) {
    results.push({ name, ok: false, error: String(error?.stack ?? error) });
  }
}
console.log(JSON.stringify(results));
