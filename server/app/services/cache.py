"""api_cache table helper and the shared HTTP call used by every external service.

Data Model §3 (table `api_cache`) and §3.3 (keys and lifetimes); TDD §9 (all external calls go
through this module, use httpx with a 3 s budget and return None on failure).

Timestamps are ISO 8601 UTC strings (`YYYY-MM-DDTHH:MM:SSZ`), so string comparison orders them.
"""
from __future__ import annotations

import json
import logging
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import httpx

log = logging.getLogger("cropcare.services")

NEVER_EXPIRES = "9999-12-31T23:59:59Z"
TS_FMT = "%Y-%m-%dT%H:%M:%SZ"

# Same DDL as Data Model §3 (schema.sql owns the real table; tests create it from this).
API_CACHE_DDL = """
CREATE TABLE IF NOT EXISTS api_cache (
  key           TEXT PRIMARY KEY,
  value_json    TEXT NOT NULL,
  fetched_at    TEXT NOT NULL,
  expires_at    TEXT NOT NULL
);
"""


def utcnow() -> datetime:
    """Current UTC time. Tests patch this to check TTL expiry."""
    return datetime.now(timezone.utc)


def _ts(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime(TS_FMT)


def get_cached(conn, key: str) -> dict | None:
    """Value stored under `key` if present and not expired, else None. Never raises."""
    if conn is None:
        return None
    try:
        row = conn.execute(
            "SELECT value_json, expires_at FROM api_cache WHERE key = ?", (key,)
        ).fetchone()
    except sqlite3.Error as exc:
        log.warning("cache read failed for %s: %s", key, exc)
        return None
    if row is None:
        return None
    value_json, expires_at = row[0], row[1]
    if expires_at <= _ts(utcnow()):
        return None
    try:
        return json.loads(value_json)
    except (TypeError, ValueError):
        return None


def put_cached(conn, key: str, value: dict, ttl_s: int | None) -> None:
    """Upsert `value` under `key` for `ttl_s` seconds (None = never expires). Never raises.

    Commits only if no transaction was open before the call, so it never commits a caller's
    half-done transaction.
    """
    if conn is None:
        return
    now = utcnow()
    expires = NEVER_EXPIRES if ttl_s is None else _ts(now + timedelta(seconds=int(ttl_s)))
    try:
        was_in_tx = conn.in_transaction
        conn.execute(
            "INSERT INTO api_cache (key, value_json, fetched_at, expires_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, "
            "fetched_at = excluded.fetched_at, expires_at = excluded.expires_at",
            (key, json.dumps(value, separators=(",", ":")), _ts(now), expires),
        )
        if not was_in_tx:
            conn.commit()
    except (sqlite3.Error, TypeError, ValueError) as exc:
        log.warning("cache write failed for %s: %s", key, exc)


# ---------------------------------------------------------------------------------------------
# External HTTP with a hard total budget.
# httpx timeouts apply per phase (connect, read, ...), so a slow server could exceed 3 s in
# total. The call runs in a small worker pool and we stop waiting at `timeout`; the worker
# finishes on its own (bounded by the same per-phase timeout).

_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="cropcare-http")


def http_json(
    method: str,
    url: str,
    *,
    timeout: float = 3.0,
    params: dict | list | None = None,
    json_body: Any = None,
    headers: dict | None = None,
) -> Any | None:
    """JSON body of a 2xx response, or None on any failure (network, timeout, status, bad JSON)."""

    def call() -> Any:
        resp = httpx.request(
            method, url, params=params, json=json_body, headers=headers,
            timeout=httpx.Timeout(timeout), follow_redirects=True,
        )
        resp.raise_for_status()
        return resp.json()

    try:
        fut = _POOL.submit(call)
        return fut.result(timeout=timeout + 0.25)
    except FutureTimeout:
        log.warning("external call timed out after %.1fs: %s", timeout, url)
        return None
    except Exception as exc:  # noqa: BLE001 - any failure means "not available"
        log.warning("external call failed: %s (%s)", url, exc.__class__.__name__)
        return None


def safe(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Decorator: a service function returns None instead of raising."""

    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception:  # noqa: BLE001
            log.exception("service %s failed", fn.__name__)
            return None

    wrapper.__name__ = fn.__name__
    wrapper.__doc__ = fn.__doc__
    wrapper.__wrapped__ = fn  # type: ignore[attr-defined]
    return wrapper
