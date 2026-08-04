"""Multi-tenant PostgreSQL connection adapter.

Pool parameters follow the platform fault-tolerance spec (section 1.2):
5 persistent / 50 burst connections per tenant cluster, 15 s connect
timeout, 30 s keep-alive probes to survive erratic maritime links.

Every transaction opens with ``SET LOCAL app.current_tenant_id`` so the
Row-Level Security policies in database/rls_policies.sql evaluate all
statements against the authenticated tenant — even if a view-layer bug
forgets a WHERE clause.
"""

import os
import threading
from contextlib import contextmanager

import psycopg2
import psycopg2.extras
from psycopg2.pool import ThreadedConnectionPool

psycopg2.extras.register_uuid()

MIN_POOL_SIZE = 5
MAX_POOL_SIZE = 50
CONNECT_TIMEOUT_SECONDS = 15
KEEPALIVE_INTERVAL_SECONDS = 30

_pool = None
_auth_pool = None
_pool_lock = threading.Lock()


def _connection_settings() -> dict:
    """Resolve DB settings from Streamlit secrets, falling back to env vars."""
    try:
        import streamlit as st

        if "database" in st.secrets:
            db = st.secrets["database"]
            return {
                "host": db["host"],
                "port": int(db.get("port", 5432)),
                "dbname": db["dbname"],
                "user": db["user"],
                "password": db["password"],
            }
    except Exception:
        pass
    return {
        "host": os.environ.get("DATABASE_HOST", "localhost"),
        "port": int(os.environ.get("DATABASE_PORT", "5432")),
        "dbname": os.environ.get("DATABASE_NAME", "grc_platform"),
        "user": os.environ.get("DATABASE_USER", "grc_app"),
        "password": os.environ.get("DATABASE_PASSWORD", ""),
    }


def get_pool() -> ThreadedConnectionPool:
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                settings = _connection_settings()
                _pool = ThreadedConnectionPool(
                    MIN_POOL_SIZE,
                    MAX_POOL_SIZE,
                    connect_timeout=CONNECT_TIMEOUT_SECONDS,
                    keepalives=1,
                    keepalives_idle=KEEPALIVE_INTERVAL_SECONDS,
                    keepalives_interval=KEEPALIVE_INTERVAL_SECONDS,
                    keepalives_count=3,
                    **settings,
                )
    return _pool


@contextmanager
def tenant_transaction(tenant_id):
    """Yield a dict cursor inside a transaction scoped to one tenant.

    ``SET LOCAL`` lasts exactly one transaction, so the RLS parameter can
    never bleed into another tenant's work when the pooled connection is
    reused. Commits on success, rolls back on any exception.
    """
    if tenant_id is None:
        raise ValueError("tenant_transaction requires an authenticated tenant_id")
    pool = get_pool()
    conn = pool.getconn()
    try:
        with conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("SET LOCAL app.current_tenant_id = %s", (str(tenant_id),))
                yield cur
    finally:
        pool.putconn(conn)


def _get_auth_pool() -> ThreadedConnectionPool:
    """Small dedicated pool for pre-authentication lookups (login by email,
    invite/portal token resolution) and provisioning. Connects as the
    `grc_auth` role (BYPASSRLS) when DATABASE_AUTH_USER is configured —
    required in production, where the main `grc_app` role is RLS-bound and
    cannot see a user row before the tenant is known. Falls back to the main
    credentials in development."""
    global _auth_pool
    if _auth_pool is None:
        with _pool_lock:
            if _auth_pool is None:
                settings = _connection_settings()
                auth_user = os.environ.get("DATABASE_AUTH_USER")
                if auth_user:
                    settings["user"] = auth_user
                    settings["password"] = os.environ.get("DATABASE_AUTH_PASSWORD", "")
                _auth_pool = ThreadedConnectionPool(
                    1,
                    10,
                    connect_timeout=CONNECT_TIMEOUT_SECONDS,
                    keepalives=1,
                    keepalives_idle=KEEPALIVE_INTERVAL_SECONDS,
                    keepalives_interval=KEEPALIVE_INTERVAL_SECONDS,
                    keepalives_count=3,
                    **settings,
                )
    return _auth_pool


@contextmanager
def system_transaction():
    """Transaction without a tenant scope — for login (email lookup precedes
    tenant knowledge), invite/token resolution, and platform provisioning.
    Uses the dedicated grc_auth/grc_ctrl pool; use sparingly.
    """
    pool = _get_auth_pool()
    conn = pool.getconn()
    try:
        with conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                yield cur
    finally:
        pool.putconn(conn)
