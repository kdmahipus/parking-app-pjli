"""
Database Abstraction Layer - entry point.

Selects the active database adapter at import time via the DB_TYPE env var,
and exposes a single, shared `db` instance used throughout the application.

Supported DB_TYPE values:
    - "mongodb"  (default) -> MongoDBDatabase
    - "couchbase"          -> CouchbaseDatabase

Resilience: if DB_TYPE=couchbase but the Couchbase cluster is unreachable
(or its env vars are incomplete), the app transparently falls back to
MongoDB. This lets a single build serve both:
  - the internal preview pod (Couchbase Capella + creds → uses Couchbase)
  - Emergent's managed deployment (only MONGO_URL injected → uses MongoDB)
without needing separate images or env overrides.

FastAPI DI pattern:
    from database import get_db

    @router.get("/things")
    async def list_things(db = Depends(get_db)):
        return await db.things.find({}, {"_id": 0}).to_list(100)

Legacy import (still supported for services / background tasks):
    from database import db
"""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv

from .interface import CollectionInterface, CursorInterface, DatabaseInterface

logger = logging.getLogger(__name__)

# Load .env at package import time, consistent with previous behavior
ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


_COUCHBASE_REQUIRED = (
    "COUCHBASE_CONNECTION_STRING",
    "COUCHBASE_BUCKET",
    "COUCHBASE_USERNAME",
    "COUCHBASE_PASSWORD",
)


def _couchbase_creds_present() -> bool:
    """Every Couchbase env var must be a non-empty string."""
    return all((os.environ.get(k) or "").strip() for k in _COUCHBASE_REQUIRED)


def _build_mongodb() -> DatabaseInterface:
    from .mongodb import MongoDBDatabase

    return MongoDBDatabase(
        connection_string=os.environ["MONGO_URL"],
        database_name=os.environ["DB_NAME"],
    )


def _build_couchbase() -> DatabaseInterface:
    from .couchbase_db import CouchbaseDatabase

    return CouchbaseDatabase(
        connection_string=os.environ["COUCHBASE_CONNECTION_STRING"],
        bucket_name=os.environ["COUCHBASE_BUCKET"],
        username=os.environ["COUCHBASE_USERNAME"],
        password=os.environ["COUCHBASE_PASSWORD"],
        deployment=os.environ.get("COUCHBASE_DEPLOYMENT", "capella"),
        trust_store_path=os.environ.get("COUCHBASE_TRUST_STORE_PATH") or None,
        cert_path=os.environ.get("COUCHBASE_CERT_PATH") or None,
        tls_verify=os.environ.get("COUCHBASE_TLS_VERIFY", "peer"),
    )


def _build_database() -> DatabaseInterface:
    db_type = (os.environ.get("DB_TYPE") or "mongodb").strip().lower()

    if db_type == "couchbase":
        # Guard: if creds are missing/empty, skip Couchbase entirely and
        # go straight to MongoDB. This avoids the multi-second SDK timeout
        # on every startup in environments (e.g. Emergent's managed
        # deployment) where only MONGO_URL is provided.
        if not _couchbase_creds_present():
            logger.warning(
                "DB_TYPE=couchbase but one or more COUCHBASE_* env vars are "
                "missing/empty; falling back to MongoDB."
            )
            return _build_mongodb()
        return _build_couchbase()

    if db_type == "mongodb":
        return _build_mongodb()

    raise ValueError(
        f"Unsupported DB_TYPE='{db_type}'. Expected 'mongodb' or 'couchbase'."
    )


class _DatabaseProxy:
    """Transparent proxy that delegates every attribute to the currently
    active DB adapter. Modules do ``from database import db`` at import
    time and keep the SAME proxy reference forever — swapping the
    underlying adapter (e.g. Couchbase → MongoDB fallback) does not
    invalidate any of those bindings.
    """

    __slots__ = ("_active",)

    def __init__(self, active: DatabaseInterface) -> None:
        object.__setattr__(self, "_active", active)

    def _swap(self, new_active: DatabaseInterface) -> None:
        object.__setattr__(self, "_active", new_active)

    def __getattr__(self, name: str):
        # Called only when normal attr lookup fails, i.e. everything
        # except _active / _swap → forward to the real adapter.
        return getattr(object.__getattribute__(self, "_active"), name)

    def __setattr__(self, name: str, value) -> None:
        setattr(object.__getattribute__(self, "_active"), name, value)


# Singleton PROXY used by services, background tasks, and FastAPI deps.
# The underlying adapter may be swapped at startup (see init_db) but the
# proxy identity is stable, so `from database import db` bindings are safe.
db: DatabaseInterface = _DatabaseProxy(_build_database())  # type: ignore[assignment]


async def init_db() -> None:
    """Connect the active database. Call once during FastAPI startup.

    If the primary adapter fails to connect AND it's Couchbase, fall back
    to MongoDB by swapping the proxy's underlying adapter in place. Every
    caller that imported ``db`` at module load time picks up the swap
    transparently — no re-import needed.
    """
    active = object.__getattribute__(db, "_active")
    try:
        await active.connect()
        return
    except Exception as exc:  # noqa: BLE001 — we intentionally catch every failure
        cls = active.__class__.__name__
        if "Couchbase" not in cls or not os.environ.get("MONGO_URL"):
            raise
        logger.error(
            "Couchbase connect failed (%s); attempting MongoDB fallback.",
            exc.__class__.__name__,
        )
        mongo = _build_mongodb()
        await mongo.connect()
        db._swap(mongo)  # type: ignore[attr-defined]
        logger.warning("Database fell back to MongoDB after Couchbase failure.")


async def close_db() -> None:
    """Disconnect. Call once during FastAPI shutdown."""
    await db.disconnect()


def get_db() -> DatabaseInterface:
    """FastAPI dependency: inject the active database into endpoints.

    Usage:
        @router.get("/x")
        async def x(db = Depends(get_db)): ...
    """
    return db


__all__ = [
    "db",
    "get_db",
    "init_db",
    "close_db",
    "DatabaseInterface",
    "CollectionInterface",
    "CursorInterface",
]
