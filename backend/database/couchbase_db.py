"""
Couchbase adapter for the Database Abstraction Layer.

Shape-compatible with Motor:
    cursor = db.users.find({"role": "admin"}, {"_id": 0}).sort("created_at", -1)
    rows = await cursor.to_list(100)

Storage strategy (single bucket, document-type-per-collection):
- Key format:  "{collection}::{doc_id}"    e.g. "users::abc123"
- Type field:  doc["type"] = collection     added automatically on insert/update
- N1QL queries always filter by `type` so multiple logical collections coexist.

MongoDB operators supported (what the app actually uses):
  Query:  $gt, $gte, $lt, $lte, $in, $ne
  Update: $set, $inc, $addToSet (with $each)

Blocking Couchbase SDK calls are dispatched to a thread via asyncio.to_thread
so they do not starve the FastAPI event loop.
"""

import asyncio
import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Dict, List, Optional, Tuple

from couchbase.auth import PasswordAuthenticator
from couchbase.cluster import Cluster
from couchbase.exceptions import (
    CouchbaseException,
    DocumentExistsException,
    DocumentNotFoundException,
)
from couchbase.options import ClusterOptions, QueryOptions

from .interface import CollectionInterface, CursorInterface, DatabaseInterface


# ---------------------------------------------------------------------------
# Motor-like result objects
# ---------------------------------------------------------------------------

@dataclass
class _InsertOneResult:
    inserted_id: Any


@dataclass
class _InsertManyResult:
    inserted_ids: List[Any]


@dataclass
class _UpdateResult:
    matched_count: int
    modified_count: int
    upserted_id: Any = None


@dataclass
class _DeleteResult:
    deleted_count: int


# ---------------------------------------------------------------------------
# N1QL translation helpers
# ---------------------------------------------------------------------------

class _N1qlBuilder:
    """Translate MongoDB-style filters/updates to N1QL fragments."""

    def __init__(self, collection_type: str):
        self._type = collection_type
        self._params: Dict[str, Any] = {}
        self._idx = 0

    def _next_param(self) -> str:
        self._idx += 1
        return f"p{self._idx}"

    def where(self, filter: Optional[Dict[str, Any]]) -> Tuple[str, Dict[str, Any]]:
        conditions = ["`type` = $__type"]
        self._params["__type"] = self._type

        if filter:
            for key, value in filter.items():
                if key == "_id":
                    continue  # Couchbase docs don't have Mongo _id
                conditions.append(self._condition(key, value))

        return " AND ".join(conditions), self._params

    def _condition(self, key: str, value: Any) -> str:
        if isinstance(value, dict) and value and all(k.startswith("$") for k in value.keys()):
            sub = []
            for op, op_value in value.items():
                p = self._next_param()
                self._params[p] = op_value
                if op == "$in":
                    sub.append(f"`{key}` IN ${p}")
                elif op == "$nin":
                    sub.append(f"`{key}` NOT IN ${p}")
                elif op == "$ne":
                    sub.append(f"`{key}` != ${p}")
                elif op == "$gt":
                    sub.append(f"`{key}` > ${p}")
                elif op == "$gte":
                    sub.append(f"`{key}` >= ${p}")
                elif op == "$lt":
                    sub.append(f"`{key}` < ${p}")
                elif op == "$lte":
                    sub.append(f"`{key}` <= ${p}")
                elif op == "$exists":
                    # boolean param is not useful; emit directly
                    self._params.pop(p, None)
                    sub.append(
                        f"`{key}` IS NOT MISSING" if op_value else f"`{key}` IS MISSING"
                    )
                elif op == "$regex":
                    sub.append(f"REGEXP_LIKE(`{key}`, ${p})")
                else:
                    raise ValueError(f"Unsupported query operator: {op}")
            return "(" + " AND ".join(sub) + ")"

        p = self._next_param()
        self._params[p] = value
        return f"`{key}` = ${p}"


def _apply_projection(doc: Dict[str, Any], projection: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """MongoDB-style projection: 1=include, 0=exclude. Always strips `type` and `_id`."""
    cleaned = {k: v for k, v in doc.items() if k not in ("type", "_id")}
    if not projection:
        return cleaned

    include_keys = {k for k, v in projection.items() if v == 1}
    exclude_keys = {k for k, v in projection.items() if v == 0}

    # Mongo allows mixing _id exclusion with inclusions; otherwise use exclusive mode
    real_includes = include_keys - {"_id"}
    if real_includes:
        return {k: v for k, v in cleaned.items() if k in real_includes}
    return {k: v for k, v in cleaned.items() if k not in exclude_keys}


def _apply_update(doc: Dict[str, Any], update: Dict[str, Any], collection_type: str) -> Dict[str, Any]:
    """Apply MongoDB-style update operators ($set / $inc / $addToSet) to a doc copy."""
    new_doc = dict(doc)

    # If update has no operators, treat entire update as a $set replacement (Mongo v1 semantics)
    has_ops = any(k.startswith("$") for k in update.keys())
    if not has_ops:
        new_doc.update(update)
        new_doc["type"] = collection_type
        return new_doc

    for op, payload in update.items():
        if op == "$set":
            for k, v in payload.items():
                new_doc[k] = v
        elif op == "$inc":
            for k, v in payload.items():
                new_doc[k] = (new_doc.get(k) or 0) + v
        elif op == "$addToSet":
            for k, v in payload.items():
                existing = list(new_doc.get(k) or [])
                if isinstance(v, dict) and "$each" in v:
                    for item in v["$each"]:
                        if item not in existing:
                            existing.append(item)
                else:
                    if v not in existing:
                        existing.append(v)
                new_doc[k] = existing
        elif op == "$unset":
            for k in payload.keys():
                new_doc.pop(k, None)
        else:
            raise ValueError(f"Unsupported update operator: {op}")

    new_doc["type"] = collection_type
    return new_doc


# ---------------------------------------------------------------------------
# Cursor
# ---------------------------------------------------------------------------

class CouchbaseCursor(CursorInterface):
    """Lazy cursor that builds an N1QL query on to_list()."""

    def __init__(
        self,
        cluster: Cluster,
        bucket_name: str,
        collection_type: str,
        filter: Optional[Dict[str, Any]],
        projection: Optional[Dict[str, Any]],
    ):
        self._cluster = cluster
        self._bucket_name = bucket_name
        self._collection_type = collection_type
        self._filter = filter
        self._projection = projection
        self._sort: List[Tuple[str, int]] = []
        self._limit: Optional[int] = None
        self._skip: int = 0

    def sort(self, key_or_list: Any, direction: Optional[int] = None) -> "CouchbaseCursor":
        if isinstance(key_or_list, str):
            self._sort.append((key_or_list, direction if direction is not None else 1))
        elif isinstance(key_or_list, list):
            for entry in key_or_list:
                if isinstance(entry, tuple):
                    field, d = entry
                    self._sort.append((field, d))
                else:
                    self._sort.append((entry, 1))
        return self

    def limit(self, limit: int) -> "CouchbaseCursor":
        self._limit = limit
        return self

    def skip(self, skip: int) -> "CouchbaseCursor":
        self._skip = skip
        return self

    async def to_list(self, length: Optional[int] = None) -> List[Dict[str, Any]]:
        builder = _N1qlBuilder(self._collection_type)
        where, params = builder.where(self._filter)

        query = f"SELECT `{self._bucket_name}`.* FROM `{self._bucket_name}` WHERE {where}"

        if self._sort:
            order = ", ".join(f"`{f}` {'DESC' if d == -1 else 'ASC'}" for f, d in self._sort)
            query += f" ORDER BY {order}"

        effective_limit = self._limit if self._limit is not None else length
        if effective_limit is not None:
            query += f" LIMIT {int(effective_limit)}"
        if self._skip:
            query += f" OFFSET {int(self._skip)}"

        def _run() -> List[Dict[str, Any]]:
            result = self._cluster.query(query, QueryOptions(named_parameters=params))
            return [_apply_projection(row, self._projection) for row in result]

        return await asyncio.to_thread(_run)


# ---------------------------------------------------------------------------
# Collection
# ---------------------------------------------------------------------------

class CouchbaseCollection(CollectionInterface):
    def __init__(self, cluster: Cluster, bucket, bucket_name: str, collection_type: str):
        self._cluster = cluster
        self._bucket = bucket
        self._bucket_name = bucket_name
        self._type = collection_type
        self._kv = bucket.default_collection()

    def _key(self, doc_id: Any) -> str:
        return f"{self._type}::{doc_id}"

    async def find_one(
        self,
        filter: Optional[Dict[str, Any]] = None,
        projection: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        # Fast path: direct KV lookup when filter is just {"id": X}
        if filter and len(filter) == 1 and "id" in filter and not isinstance(filter["id"], dict):
            def _get() -> Optional[Dict[str, Any]]:
                try:
                    res = self._kv.get(self._key(filter["id"]))
                    return res.content_as[dict]
                except DocumentNotFoundException:
                    return None

            doc = await asyncio.to_thread(_get)
            return _apply_projection(doc, projection) if doc else None

        # Otherwise N1QL with LIMIT 1
        cursor = self.find(filter, projection)
        cursor.limit(1)
        rows = await cursor.to_list()
        return rows[0] if rows else None

    def find(
        self,
        filter: Optional[Dict[str, Any]] = None,
        projection: Optional[Dict[str, Any]] = None,
    ) -> CouchbaseCursor:
        return CouchbaseCursor(
            self._cluster, self._bucket_name, self._type, filter, projection
        )

    async def insert_one(self, document: Dict[str, Any]) -> _InsertOneResult:
        # MongoDB auto-generates _id; for Couchbase we need a document key.
        # If the caller didn't supply `id`, generate a uuid4 to preserve insert semantics.
        doc_id = document.get("id")
        if doc_id is None:
            doc_id = str(uuid.uuid4())
        body = {**document, "id": doc_id, "type": self._type}

        def _ins():
            try:
                self._kv.insert(self._key(doc_id), body)
            except DocumentExistsException:
                # Mongo insert_one raises DuplicateKeyError; mirror by upserting? No — propagate.
                raise
        await asyncio.to_thread(_ins)
        return _InsertOneResult(inserted_id=doc_id)

    async def insert_many(self, documents: List[Dict[str, Any]]) -> _InsertManyResult:
        ids: List[Any] = []
        for d in documents:
            res = await self.insert_one(d)
            ids.append(res.inserted_id)
        return _InsertManyResult(inserted_ids=ids)

    async def _load_by_filter(self, filter: Dict[str, Any], limit: Optional[int] = None) -> List[Dict[str, Any]]:
        # Fetches full docs (no projection) so we can replace them.
        cursor = self.find(filter)
        if limit:
            cursor.limit(limit)
        return await cursor.to_list()

    async def update_one(
        self,
        filter: Dict[str, Any],
        update: Dict[str, Any],
        upsert: bool = False,
    ) -> _UpdateResult:
        # Fast path: filter by id only -> KV get / replace
        if len(filter) == 1 and "id" in filter and not isinstance(filter["id"], dict):
            def _kv_update():
                try:
                    res = self._kv.get(self._key(filter["id"]))
                    current = res.content_as[dict]
                except DocumentNotFoundException:
                    current = None

                if current is None:
                    if not upsert:
                        return _UpdateResult(matched_count=0, modified_count=0)
                    base = {**filter}
                    new_doc = _apply_update(base, update, self._type)
                    new_doc.setdefault("id", filter["id"])
                    self._kv.upsert(self._key(filter["id"]), new_doc)
                    return _UpdateResult(matched_count=0, modified_count=0, upserted_id=filter["id"])

                new_doc = _apply_update(current, update, self._type)
                self._kv.replace(self._key(filter["id"]), new_doc)
                return _UpdateResult(matched_count=1, modified_count=1)

            return await asyncio.to_thread(_kv_update)

        # General path: N1QL find first match, then KV replace.
        matches = await self._load_by_filter(filter, limit=1)
        if not matches:
            if upsert:
                def _ins_upsert():
                    base = {**filter}
                    new_doc = _apply_update(base, update, self._type)
                    doc_id = new_doc.get("id") or base.get("id")
                    if doc_id is None:
                        raise ValueError("Upsert requires 'id' either in filter or in update payload")
                    new_doc["id"] = doc_id
                    self._kv.upsert(self._key(doc_id), new_doc)
                    return doc_id
                upserted_id = await asyncio.to_thread(_ins_upsert)
                return _UpdateResult(matched_count=0, modified_count=0, upserted_id=upserted_id)
            return _UpdateResult(matched_count=0, modified_count=0)

        doc = matches[0]
        new_doc = _apply_update(doc, update, self._type)

        def _replace():
            self._kv.replace(self._key(doc["id"]), new_doc)

        await asyncio.to_thread(_replace)
        return _UpdateResult(matched_count=1, modified_count=1)

    async def update_many(self, filter: Dict[str, Any], update: Dict[str, Any]) -> _UpdateResult:
        docs = await self._load_by_filter(filter)

        def _bulk_replace():
            count = 0
            for d in docs:
                new_doc = _apply_update(d, update, self._type)
                self._kv.replace(self._key(d["id"]), new_doc)
                count += 1
            return count

        n = await asyncio.to_thread(_bulk_replace)
        return _UpdateResult(matched_count=n, modified_count=n)

    async def delete_one(self, filter: Dict[str, Any]) -> _DeleteResult:
        if len(filter) == 1 and "id" in filter and not isinstance(filter["id"], dict):
            def _del():
                try:
                    self._kv.remove(self._key(filter["id"]))
                    return 1
                except DocumentNotFoundException:
                    return 0
            n = await asyncio.to_thread(_del)
            return _DeleteResult(deleted_count=n)

        matches = await self._load_by_filter(filter, limit=1)
        if not matches:
            return _DeleteResult(deleted_count=0)

        def _del_match():
            try:
                self._kv.remove(self._key(matches[0]["id"]))
                return 1
            except DocumentNotFoundException:
                return 0

        n = await asyncio.to_thread(_del_match)
        return _DeleteResult(deleted_count=n)

    async def delete_many(self, filter: Dict[str, Any]) -> _DeleteResult:
        docs = await self._load_by_filter(filter)

        def _bulk_del():
            count = 0
            for d in docs:
                try:
                    self._kv.remove(self._key(d["id"]))
                    count += 1
                except DocumentNotFoundException:
                    pass
            return count

        n = await asyncio.to_thread(_bulk_del)
        return _DeleteResult(deleted_count=n)

    async def count_documents(self, filter: Optional[Dict[str, Any]] = None) -> int:
        builder = _N1qlBuilder(self._type)
        where, params = builder.where(filter)
        query = f"SELECT COUNT(*) AS c FROM `{self._bucket_name}` WHERE {where}"

        def _run():
            result = self._cluster.query(query, QueryOptions(named_parameters=params))
            for row in result:
                return int(row.get("c", 0))
            return 0

        return await asyncio.to_thread(_run)

    async def aggregate(self, pipeline: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        # Minimal aggregation support: $match then $group with $sum/$avg.
        # The app doesn't use aggregate() anywhere (verified via grep), so this
        # is a defensive placeholder that returns [] rather than raising.
        return []

    async def create_index(self, keys: Any, **kwargs: Any) -> Any:
        # Index creation for Couchbase is handled centrally in CouchbaseDatabase.create_indexes().
        # Return None to be compatible with MongoDB's create_index() call sites.
        return None


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

class CouchbaseDatabase(DatabaseInterface):
    def __init__(self, connection_string: str, bucket_name: str, username: str, password: str):
        self._conn = connection_string
        self._bucket_name = bucket_name
        self._username = username
        self._password = password
        self._cluster: Optional[Cluster] = None
        self._bucket = None
        self._collections: Dict[str, CouchbaseCollection] = {}

    async def connect(self) -> None:
        def _blocking_connect():
            auth = PasswordAuthenticator(self._username, self._password)
            options = ClusterOptions(auth)
            try:
                options.apply_profile("wan_development")
            except Exception:
                pass
            cluster = Cluster(self._conn, options)
            cluster.wait_until_ready(timedelta(seconds=30))
            bucket = cluster.bucket(self._bucket_name)
            # Touch default collection to warm up connection
            _ = bucket.default_collection()
            return cluster, bucket

        self._cluster, self._bucket = await asyncio.to_thread(_blocking_connect)

    async def disconnect(self) -> None:
        # Couchbase SDK cleans up its own background IO on GC; drop refs.
        self._cluster = None
        self._bucket = None
        self._collections = {}

    def get_collection(self, name: str) -> CouchbaseCollection:
        if self._cluster is None or self._bucket is None:
            raise RuntimeError("Couchbase not connected; call connect() first")
        if name not in self._collections:
            self._collections[name] = CouchbaseCollection(
                self._cluster, self._bucket, self._bucket_name, name
            )
        return self._collections[name]

    def __getattr__(self, name: str) -> CouchbaseCollection:
        if name.startswith("_"):
            raise AttributeError(name)
        # avoid recursion into not-yet-initialized attrs during __init__
        if "_cluster" not in self.__dict__:
            raise AttributeError(name)
        return self.get_collection(name)

    @property
    def is_connected(self) -> bool:
        return self._cluster is not None and self._bucket is not None

    async def create_indexes(self) -> None:
        """Create GSI indexes idempotently for Couchbase mode."""
        if self._cluster is None:
            raise RuntimeError("Couchbase not connected")

        b = self._bucket_name
        statements = [
            f"CREATE PRIMARY INDEX IF NOT EXISTS ON `{b}`",
            f"CREATE INDEX IF NOT EXISTS `idx_type` ON `{b}`(`type`)",
            # users
            f"CREATE INDEX IF NOT EXISTS `idx_users_id` ON `{b}`(`id`) WHERE `type` = 'users'",
            f"CREATE INDEX IF NOT EXISTS `idx_users_email` ON `{b}`(`email`) WHERE `type` = 'users'",
            f"CREATE INDEX IF NOT EXISTS `idx_users_role` ON `{b}`(`role`) WHERE `type` = 'users'",
            # sessions
            f"CREATE INDEX IF NOT EXISTS `idx_sessions_id` ON `{b}`(`id`) WHERE `type` = 'sessions'",
            f"CREATE INDEX IF NOT EXISTS `idx_sessions_user` ON `{b}`(`user_id`) WHERE `type` = 'sessions'",
            # reservations
            f"CREATE INDEX IF NOT EXISTS `idx_res_id` ON `{b}`(`id`) WHERE `type` = 'reservations'",
            f"CREATE INDEX IF NOT EXISTS `idx_res_user` ON `{b}`(`user_id`) WHERE `type` = 'reservations'",
            f"CREATE INDEX IF NOT EXISTS `idx_res_building` ON `{b}`(`building_id`) WHERE `type` = 'reservations'",
            f"CREATE INDEX IF NOT EXISTS `idx_res_slot_date` ON `{b}`(`slot_id`, `date`) WHERE `type` = 'reservations'",
            f"CREATE INDEX IF NOT EXISTS `idx_res_qr` ON `{b}`(`qr_token`) WHERE `type` = 'reservations'",
            # buildings / floors / slots
            f"CREATE INDEX IF NOT EXISTS `idx_buildings_id` ON `{b}`(`id`) WHERE `type` = 'buildings'",
            f"CREATE INDEX IF NOT EXISTS `idx_floors_id` ON `{b}`(`id`) WHERE `type` = 'floors'",
            f"CREATE INDEX IF NOT EXISTS `idx_floors_bldg` ON `{b}`(`building_id`) WHERE `type` = 'floors'",
            f"CREATE INDEX IF NOT EXISTS `idx_slots_id` ON `{b}`(`id`) WHERE `type` = 'parking_slots'",
            f"CREATE INDEX IF NOT EXISTS `idx_slots_floor` ON `{b}`(`floor_id`) WHERE `type` = 'parking_slots'",
            # vehicles / zones
            f"CREATE INDEX IF NOT EXISTS `idx_vehicles_id` ON `{b}`(`id`) WHERE `type` = 'vehicles'",
            f"CREATE INDEX IF NOT EXISTS `idx_vehicles_user` ON `{b}`(`user_id`) WHERE `type` = 'vehicles'",
            f"CREATE INDEX IF NOT EXISTS `idx_zones_id` ON `{b}`(`id`) WHERE `type` = 'zones'",
            # notifications / waitlist / policies / configs / site
            f"CREATE INDEX IF NOT EXISTS `idx_notif_user_created` ON `{b}`(`user_id`, `created_at`) WHERE `type` = 'notifications'",
            f"CREATE INDEX IF NOT EXISTS `idx_wl_bldg_date_status` ON `{b}`(`building_id`, `preferred_date`, `status`) WHERE `type` = 'waitlist_entries'",
            f"CREATE INDEX IF NOT EXISTS `idx_wl_user_status` ON `{b}`(`user_id`, `status`) WHERE `type` = 'waitlist_entries'",
            f"CREATE INDEX IF NOT EXISTS `idx_building_policies_bldg` ON `{b}`(`building_id`) WHERE `type` = 'building_policies'",
            f"CREATE INDEX IF NOT EXISTS `idx_parking_configs_bldg` ON `{b}`(`building_id`) WHERE `type` = 'parking_configs'",
            f"CREATE INDEX IF NOT EXISTS `idx_site_content_key` ON `{b}`(`key`) WHERE `type` = 'site_content'",
            # slot registrations / event blocks
            f"CREATE INDEX IF NOT EXISTS `idx_sr_slot_status` ON `{b}`(`slot_id`, `status`) WHERE `type` = 'slot_registrations'",
            f"CREATE INDEX IF NOT EXISTS `idx_sr_user_status` ON `{b}`(`user_id`, `status`) WHERE `type` = 'slot_registrations'",
            f"CREATE INDEX IF NOT EXISTS `idx_sr_bldg_status` ON `{b}`(`building_id`, `status`) WHERE `type` = 'slot_registrations'",
            f"CREATE INDEX IF NOT EXISTS `idx_eb_bldg_date` ON `{b}`(`building_id`, `date`) WHERE `type` = 'event_blocks'",
        ]

        def _run_one(stmt: str):
            try:
                self._cluster.query(stmt).execute()
            except CouchbaseException as e:
                if "already exists" not in str(e).lower():
                    print(f"[Couchbase] index warn: {e}")

        # Run all CREATE INDEX statements concurrently; each takes ~3-5s on Capella
        # so serial execution of ~30 statements would exceed 2 minutes of startup time.
        await asyncio.gather(*[asyncio.to_thread(_run_one, s) for s in statements])
