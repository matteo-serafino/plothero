-- Waitlist for "plothero for teams". No IP address, user agent or hash is stored.
CREATE TABLE waitlist (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT NOT NULL UNIQUE,      -- trimmed and lowercased
  company TEXT NOT NULL,
  use_case TEXT,
  consent_at TEXT NOT NULL,        -- ISO 8601 UTC, last consent
  notice_version TEXT NOT NULL,    -- privacy notice shown, e.g. "2026-11"
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE INDEX waitlist_updated_at ON waitlist (updated_at);
