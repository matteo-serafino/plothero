"""Behaviour of the waitlist Worker (``worker/``).

Runs ``tests/waitlist_harness.mjs`` in Node. The harness fakes Cloudflare D1
with ``node:sqlite`` and the real migration, and fakes the rate limit binding.
Skipped when ``node`` or ``node:sqlite`` is not available.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")
HARNESS = Path(__file__).with_name("waitlist_harness.mjs")

WORKER_DIR = Path(__file__).resolve().parent.parent / "worker"

# The release workflow copies only tests/ to a temp dir, where worker/ is missing.
pytestmark = [
    pytest.mark.skipif(NODE is None, reason="node is not installed"),
    pytest.mark.skipif(not WORKER_DIR.is_dir(), reason="worker/ is not next to tests/"),
]


def _has_sqlite():
    if NODE is None:
        return False
    probe = subprocess.run([NODE, "-e", "require('node:sqlite')"], capture_output=True, check=False)
    return probe.returncode == 0


@pytest.fixture(scope="module")
def results():
    if not _has_sqlite():
        pytest.skip("node:sqlite is not available (needs Node 22.5 or newer)")
    proc = subprocess.run(
        [NODE, "--no-warnings", str(HARNESS)], capture_output=True, text=True, timeout=60, check=False
    )
    assert proc.returncode == 0, proc.stderr
    return {r["name"]: r for r in json.loads(proc.stdout)}


CASES = [
    "valid_post_redirects_and_stores",
    "optional_use_case_is_null",
    "duplicate_email_upserts_keeping_created_at",
    "honeypot_redirects_and_stores_nothing",
    "missing_consent_is_400",
    "bad_emails_are_400",
    "long_or_empty_fields_are_400",
    "control_characters_are_stripped",
    "sql_injection_is_stored_as_text",
    "wrong_origin_is_403",
    "wrong_content_type_is_415",
    "oversized_body_is_413",
    "chunked_body_is_capped_while_streaming",
    "non_post_is_405",
    "unknown_path_is_404",
    "rate_limited_is_429_and_key_is_not_stored",
    "daily_cap_is_503",
    "database_error_is_500",
    "cleanup_boundary_at_twelve_months",
    "scheduled_runs_cleanup",
]


@pytest.mark.parametrize("name", CASES)
def test_waitlist_case(results, name):
    assert name in results, f"harness did not run {name}"
    assert results[name]["ok"], results[name].get("error")


def test_harness_runs_no_unlisted_cases(results):
    assert sorted(results) == sorted(CASES)
