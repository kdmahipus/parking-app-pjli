"""
Admin-only system information endpoints.
Currently exposes which database backend is active so admins can see at a
glance whether the app is running against MongoDB or Couchbase Capella.
"""

import os

from fastapi import APIRouter, Depends

from database import db
from auth.security import require_admin

router = APIRouter()


@router.get("/system/db-info")
async def get_db_info(_: dict = Depends(require_admin)):
    """Return active DB adapter metadata for the admin UI badge."""
    db_type = os.environ.get("DB_TYPE", "mongodb").strip().lower()

    info: dict = {
        "db_type": db_type,
        "connected": bool(getattr(db, "is_connected", False)),
    }

    if db_type == "mongodb":
        info["label"] = "MongoDB"
        info["database_name"] = os.environ.get("DB_NAME", "")
        # Host (without credentials) for the badge tooltip
        mongo_url = os.environ.get("MONGO_URL", "")
        if "@" in mongo_url:
            # mongodb://user:pass@host:port/db  ->  host:port
            info["host"] = mongo_url.split("@", 1)[1].split("/", 1)[0]
        else:
            info["host"] = mongo_url.replace("mongodb://", "").split("/", 1)[0]
    elif db_type == "couchbase":
        info["label"] = "Couchbase Capella"
        info["database_name"] = os.environ.get("COUCHBASE_BUCKET", "")
        info["host"] = (
            os.environ.get("COUCHBASE_CONNECTION_STRING", "")
            .replace("couchbases://", "")
            .replace("couchbase://", "")
        )
    else:
        info["label"] = db_type

    return info
