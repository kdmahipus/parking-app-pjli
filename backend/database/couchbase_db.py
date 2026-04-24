"""
Couchbase Implementation of the Database Interface.

This module implements the common DatabaseInterface for Couchbase,
supporting both Couchbase Capella (cloud) and Couchbase Enterprise (on-premise).

Document Key Strategy:
- Documents are stored with keys in format: {type}::{id}
- Example: "user::abc123", "building::xyz789"
- A "type" field is added to each document for N1QL queries
"""

import os
import asyncio
from datetime import timedelta
from typing import Any, Dict, List, Optional
from couchbase.cluster import Cluster
from couchbase.options import ClusterOptions, QueryOptions
from couchbase.auth import PasswordAuthenticator
from couchbase.exceptions import DocumentNotFoundException, CouchbaseException
from couchbase.result import QueryResult

from .interface import DatabaseInterface, CollectionInterface, CursorInterface


class CouchbaseCursor(CursorInterface):
    """Couchbase query result cursor wrapper."""
    
    def __init__(self, results: List[Dict[str, Any]]):
        self._results = results
        self._sort_key = None
        self._sort_direction = 1
        self._limit_val = None
        self._skip_val = 0
    
    async def to_list(self, length: Optional[int] = None) -> List[Dict[str, Any]]:
        results = self._results
        
        # Apply sorting if specified
        if self._sort_key:
            reverse = self._sort_direction == -1
            if isinstance(self._sort_key, list):
                # Multiple sort keys
                for key, direction in reversed(self._sort_key):
                    reverse = direction == -1
                    results = sorted(results, key=lambda x: x.get(key, ''), reverse=reverse)
            else:
                results = sorted(results, key=lambda x: x.get(self._sort_key, ''), reverse=reverse)
        
        # Apply skip
        if self._skip_val:
            results = results[self._skip_val:]
        
        # Apply limit
        if self._limit_val:
            results = results[:self._limit_val]
        elif length:
            results = results[:length]
        
        return results
    
    def sort(self, key_or_list: Any, direction: Optional[int] = None) -> 'CouchbaseCursor':
        if direction is not None:
            self._sort_key = key_or_list
            self._sort_direction = direction
        else:
            self._sort_key = key_or_list
        return self
    
    def limit(self, limit: int) -> 'CouchbaseCursor':
        self._limit_val = limit
        return self
    
    def skip(self, skip: int) -> 'CouchbaseCursor':
        self._skip_val = skip
        return self


class CouchbaseCollection(CollectionInterface):
    """Couchbase collection (document type) wrapper."""
    
    def __init__(self, cluster: Cluster, bucket_name: str, collection_type: str):
        self._cluster = cluster
        self._bucket_name = bucket_name
        self._collection_type = collection_type  # e.g., "user", "building"
        self._bucket = None
        self._collection = None
    
    def _get_collection(self):
        """Get the default collection from the bucket."""
        if self._bucket is None:
            self._bucket = self._cluster.bucket(self._bucket_name)
            self._collection = self._bucket.default_collection()
        return self._collection
    
    def _make_key(self, doc_id: str) -> str:
        """Create a document key from type and id."""
        return f"{self._collection_type}::{doc_id}"
    
    def _translate_filter_to_n1ql(self, filter: Dict[str, Any]) -> tuple:
        """Translate MongoDB-style filter to N1QL WHERE clause."""
        conditions = [f"type = '{self._collection_type}'"]
        params = {}
        param_idx = 0
        
        for key, value in filter.items():
            if key == "_id":
                continue  # Skip MongoDB's _id
            
            param_name = f"p{param_idx}"
            
            if isinstance(value, dict):
                # Handle operators like $in, $ne, $gt, etc.
                for op, op_value in value.items():
                    if op == "$in":
                        conditions.append(f"`{key}` IN ${param_name}")
                        params[param_name] = op_value
                    elif op == "$ne":
                        conditions.append(f"`{key}` != ${param_name}")
                        params[param_name] = op_value
                    elif op == "$gt":
                        conditions.append(f"`{key}` > ${param_name}")
                        params[param_name] = op_value
                    elif op == "$gte":
                        conditions.append(f"`{key}` >= ${param_name}")
                        params[param_name] = op_value
                    elif op == "$lt":
                        conditions.append(f"`{key}` < ${param_name}")
                        params[param_name] = op_value
                    elif op == "$lte":
                        conditions.append(f"`{key}` <= ${param_name}")
                        params[param_name] = op_value
                    elif op == "$exists":
                        if op_value:
                            conditions.append(f"`{key}` IS NOT MISSING")
                        else:
                            conditions.append(f"`{key}` IS MISSING")
                    elif op == "$regex":
                        conditions.append(f"REGEXP_LIKE(`{key}`, ${param_name})")
                        params[param_name] = op_value
                    param_idx += 1
            else:
                conditions.append(f"`{key}` = ${param_name}")
                params[param_name] = value
                param_idx += 1
        
        where_clause = " AND ".join(conditions)
        return where_clause, params
    
    def _apply_projection(self, doc: Dict[str, Any], projection: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Apply MongoDB-style projection to a document."""
        if not projection:
            # Remove internal fields
            result = {k: v for k, v in doc.items() if k not in ('_id', 'type')}
            return result
        
        # Check if it's inclusion or exclusion
        has_inclusion = any(v == 1 for v in projection.values() if v != 0)
        has_exclusion = any(v == 0 for v in projection.values())
        
        if has_inclusion and not has_exclusion:
            # Inclusion mode - only include specified fields
            result = {}
            for key, include in projection.items():
                if include == 1 and key in doc:
                    result[key] = doc[key]
        else:
            # Exclusion mode - exclude specified fields
            result = {}
            for key, value in doc.items():
                if key in ('_id', 'type'):
                    continue
                if key not in projection or projection.get(key) != 0:
                    result[key] = value
        
        return result
    
    async def find_one(
        self, 
        filter: Dict[str, Any], 
        projection: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        """Find a single document matching the filter."""
        # If filter has 'id', try direct key lookup first (faster)
        if 'id' in filter and len(filter) == 1:
            try:
                collection = self._get_collection()
                key = self._make_key(filter['id'])
                result = collection.get(key)
                doc = result.content_as[dict]
                return self._apply_projection(doc, projection)
            except DocumentNotFoundException:
                return None
        
        # Otherwise, use N1QL query
        where_clause, params = self._translate_filter_to_n1ql(filter)
        query = f"SELECT * FROM `{self._bucket_name}` WHERE {where_clause} LIMIT 1"
        
        try:
            result = self._cluster.query(query, QueryOptions(named_parameters=params))
            for row in result:
                doc = row.get(self._bucket_name, row)
                return self._apply_projection(doc, projection)
            return None
        except CouchbaseException as e:
            print(f"[Couchbase] Query error: {e}")
            return None
    
    async def find(
        self, 
        filter: Dict[str, Any], 
        projection: Optional[Dict[str, Any]] = None,
        sort: Optional[List[tuple]] = None,
        limit: Optional[int] = None
    ) -> CouchbaseCursor:
        """Find documents matching the filter."""
        where_clause, params = self._translate_filter_to_n1ql(filter)
        query = f"SELECT * FROM `{self._bucket_name}` WHERE {where_clause}"
        
        # Add ORDER BY if sort specified
        if sort:
            order_parts = []
            for key, direction in sort:
                order_dir = "ASC" if direction == 1 else "DESC"
                order_parts.append(f"`{key}` {order_dir}")
            query += f" ORDER BY {', '.join(order_parts)}"
        
        # Add LIMIT if specified
        if limit:
            query += f" LIMIT {limit}"
        
        try:
            result = self._cluster.query(query, QueryOptions(named_parameters=params))
            docs = []
            for row in result:
                doc = row.get(self._bucket_name, row)
                docs.append(self._apply_projection(doc, projection))
            return CouchbaseCursor(docs)
        except CouchbaseException as e:
            print(f"[Couchbase] Query error: {e}")
            return CouchbaseCursor([])
    
    async def insert_one(self, document: Dict[str, Any]) -> Any:
        """Insert a single document."""
        collection = self._get_collection()
        doc_id = document.get('id')
        if not doc_id:
            raise ValueError("Document must have an 'id' field")
        
        key = self._make_key(doc_id)
        doc_with_type = {**document, 'type': self._collection_type}
        
        try:
            result = collection.insert(key, doc_with_type)
            return result
        except CouchbaseException as e:
            print(f"[Couchbase] Insert error: {e}")
            raise
    
    async def insert_many(self, documents: List[Dict[str, Any]]) -> Any:
        """Insert multiple documents."""
        results = []
        for doc in documents:
            result = await self.insert_one(doc)
            results.append(result)
        return results
    
    async def update_one(
        self, 
        filter: Dict[str, Any], 
        update: Dict[str, Any],
        upsert: bool = False
    ) -> Any:
        """Update a single document."""
        collection = self._get_collection()
        
        # Handle $set operator
        update_fields = update.get('$set', update)
        
        # If filter has 'id', use direct key operation
        if 'id' in filter:
            key = self._make_key(filter['id'])
            try:
                result = collection.get(key)
                doc = result.content_as[dict]
                doc.update(update_fields)
                return collection.replace(key, doc)
            except DocumentNotFoundException:
                if upsert:
                    doc = {**filter, **update_fields, 'type': self._collection_type}
                    return collection.insert(key, doc)
                return None
        
        # Otherwise, find and update
        existing = await self.find_one(filter)
        if existing:
            key = self._make_key(existing['id'])
            doc = {**existing, **update_fields, 'type': self._collection_type}
            return collection.replace(key, doc)
        elif upsert:
            doc = {**filter, **update_fields, 'type': self._collection_type}
            doc_id = doc.get('id')
            if doc_id:
                key = self._make_key(doc_id)
                return collection.insert(key, doc)
        return None
    
    async def update_many(
        self, 
        filter: Dict[str, Any], 
        update: Dict[str, Any]
    ) -> Any:
        """Update multiple documents."""
        update_fields = update.get('$set', update)
        
        # Find all matching documents
        cursor = await self.find(filter)
        docs = await cursor.to_list()
        
        collection = self._get_collection()
        count = 0
        for doc in docs:
            key = self._make_key(doc['id'])
            updated_doc = {**doc, **update_fields, 'type': self._collection_type}
            collection.replace(key, updated_doc)
            count += 1
        
        return {'modified_count': count}
    
    async def delete_one(self, filter: Dict[str, Any]) -> Any:
        """Delete a single document."""
        collection = self._get_collection()
        
        if 'id' in filter:
            key = self._make_key(filter['id'])
            try:
                return collection.remove(key)
            except DocumentNotFoundException:
                return None
        
        # Find and delete
        existing = await self.find_one(filter)
        if existing:
            key = self._make_key(existing['id'])
            return collection.remove(key)
        return None
    
    async def delete_many(self, filter: Dict[str, Any]) -> Any:
        """Delete multiple documents."""
        cursor = await self.find(filter)
        docs = await cursor.to_list()
        
        collection = self._get_collection()
        count = 0
        for doc in docs:
            key = self._make_key(doc['id'])
            try:
                collection.remove(key)
                count += 1
            except DocumentNotFoundException:
                pass
        
        return {'deleted_count': count}
    
    async def count_documents(self, filter: Dict[str, Any]) -> int:
        """Count documents matching the filter."""
        where_clause, params = self._translate_filter_to_n1ql(filter)
        query = f"SELECT COUNT(*) as count FROM `{self._bucket_name}` WHERE {where_clause}"
        
        try:
            result = self._cluster.query(query, QueryOptions(named_parameters=params))
            for row in result:
                return row.get('count', 0)
            return 0
        except CouchbaseException as e:
            print(f"[Couchbase] Count error: {e}")
            return 0
    
    async def aggregate(self, pipeline: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Run an aggregation pipeline (translated to N1QL)."""
        # Basic aggregation translation - handles common cases
        # Complex aggregations may need custom N1QL
        
        base_query = f"SELECT * FROM `{self._bucket_name}` WHERE type = '{self._collection_type}'"
        
        for stage in pipeline:
            if '$match' in stage:
                where_clause, _ = self._translate_filter_to_n1ql(stage['$match'])
                base_query = f"SELECT * FROM `{self._bucket_name}` WHERE {where_clause}"
            elif '$group' in stage:
                group = stage['$group']
                group_id = group.get('_id')
                
                select_parts = []
                if group_id:
                    if isinstance(group_id, str) and group_id.startswith('$'):
                        field = group_id[1:]
                        select_parts.append(f"`{field}`")
                
                for key, value in group.items():
                    if key == '_id':
                        continue
                    if isinstance(value, dict):
                        if '$sum' in value:
                            select_parts.append(f"COUNT(*) as `{key}`")
                        elif '$avg' in value:
                            field = value['$avg'][1:] if value['$avg'].startswith('$') else value['$avg']
                            select_parts.append(f"AVG(`{field}`) as `{key}`")
                
                if group_id and isinstance(group_id, str) and group_id.startswith('$'):
                    field = group_id[1:]
                    base_query = f"SELECT {', '.join(select_parts)} FROM `{self._bucket_name}` WHERE type = '{self._collection_type}' GROUP BY `{field}`"
                else:
                    base_query = f"SELECT {', '.join(select_parts)} FROM `{self._bucket_name}` WHERE type = '{self._collection_type}'"
        
        try:
            result = self._cluster.query(base_query)
            return [row for row in result]
        except CouchbaseException as e:
            print(f"[Couchbase] Aggregation error: {e}")
            return []


class CouchbaseDatabase(DatabaseInterface):
    """Couchbase database implementation."""
    
    def __init__(
        self, 
        connection_string: str, 
        bucket_name: str,
        username: str,
        password: str
    ):
        self._connection_string = connection_string
        self._bucket_name = bucket_name
        self._username = username
        self._password = password
        self._cluster: Optional[Cluster] = None
        self._bucket = None
        self._collections: Dict[str, CouchbaseCollection] = {}
    
    async def connect(self) -> None:
        """Establish Couchbase connection."""
        auth = PasswordAuthenticator(self._username, self._password)
        options = ClusterOptions(auth)
        
        # Connect to cluster
        self._cluster = Cluster(self._connection_string, options)
        
        # Wait for cluster to be ready
        self._cluster.wait_until_ready(timedelta(seconds=30))
        
        # Get bucket
        self._bucket = self._cluster.bucket(self._bucket_name)
        
        print(f"[Couchbase] Connected to cluster, bucket: {self._bucket_name}")
    
    async def disconnect(self) -> None:
        """Close Couchbase connection."""
        if self._cluster:
            # Couchbase SDK handles connection cleanup automatically
            self._cluster = None
            self._bucket = None
            self._collections = {}
            print("[Couchbase] Disconnected")
    
    def get_collection(self, name: str) -> CouchbaseCollection:
        """Get a Couchbase collection (document type) by name."""
        if name not in self._collections:
            if self._cluster is None:
                raise RuntimeError("Database not connected. Call connect() first.")
            self._collections[name] = CouchbaseCollection(
                self._cluster, 
                self._bucket_name, 
                name
            )
        return self._collections[name]
    
    async def create_indexes(self) -> None:
        """Create Couchbase GSI indexes for the application."""
        if self._cluster is None:
            raise RuntimeError("Database not connected")
        
        # Primary index (required for ad-hoc queries)
        indexes = [
            f"CREATE PRIMARY INDEX IF NOT EXISTS `idx_primary` ON `{self._bucket_name}`",
            
            # Type index for document type filtering
            f"CREATE INDEX IF NOT EXISTS `idx_type` ON `{self._bucket_name}`(type)",
            
            # User indexes
            f"CREATE INDEX IF NOT EXISTS `idx_user_id` ON `{self._bucket_name}`(id) WHERE type = 'users'",
            f"CREATE INDEX IF NOT EXISTS `idx_user_email` ON `{self._bucket_name}`(email) WHERE type = 'users'",
            f"CREATE INDEX IF NOT EXISTS `idx_user_role` ON `{self._bucket_name}`(role) WHERE type = 'users'",
            
            # Building indexes
            f"CREATE INDEX IF NOT EXISTS `idx_building_id` ON `{self._bucket_name}`(id) WHERE type = 'buildings'",
            
            # Floor indexes
            f"CREATE INDEX IF NOT EXISTS `idx_floor_id` ON `{self._bucket_name}`(id) WHERE type = 'floors'",
            f"CREATE INDEX IF NOT EXISTS `idx_floor_building` ON `{self._bucket_name}`(building_id) WHERE type = 'floors'",
            
            # Parking slot indexes
            f"CREATE INDEX IF NOT EXISTS `idx_slot_id` ON `{self._bucket_name}`(id) WHERE type = 'parking_slots'",
            f"CREATE INDEX IF NOT EXISTS `idx_slot_floor` ON `{self._bucket_name}`(floor_id) WHERE type = 'parking_slots'",
            
            # Reservation indexes
            f"CREATE INDEX IF NOT EXISTS `idx_reservation_id` ON `{self._bucket_name}`(id) WHERE type = 'reservations'",
            f"CREATE INDEX IF NOT EXISTS `idx_reservation_user` ON `{self._bucket_name}`(user_id) WHERE type = 'reservations'",
            f"CREATE INDEX IF NOT EXISTS `idx_reservation_date` ON `{self._bucket_name}`(date) WHERE type = 'reservations'",
            f"CREATE INDEX IF NOT EXISTS `idx_reservation_slot_date` ON `{self._bucket_name}`(slot_id, date) WHERE type = 'reservations'",
            
            # Vehicle indexes
            f"CREATE INDEX IF NOT EXISTS `idx_vehicle_id` ON `{self._bucket_name}`(id) WHERE type = 'vehicles'",
            f"CREATE INDEX IF NOT EXISTS `idx_vehicle_user` ON `{self._bucket_name}`(user_id) WHERE type = 'vehicles'",
            f"CREATE INDEX IF NOT EXISTS `idx_vehicle_plate` ON `{self._bucket_name}`(plate_number) WHERE type = 'vehicles'",
            
            # Session indexes
            f"CREATE INDEX IF NOT EXISTS `idx_session_id` ON `{self._bucket_name}`(id) WHERE type = 'sessions'",
            f"CREATE INDEX IF NOT EXISTS `idx_session_user` ON `{self._bucket_name}`(user_id) WHERE type = 'sessions'",
            
            # Notification indexes
            f"CREATE INDEX IF NOT EXISTS `idx_notification_user` ON `{self._bucket_name}`(user_id) WHERE type = 'notifications'",
            
            # Zone indexes
            f"CREATE INDEX IF NOT EXISTS `idx_zone_id` ON `{self._bucket_name}`(id) WHERE type = 'zones'",
        ]
        
        for index_query in indexes:
            try:
                self._cluster.query(index_query)
            except CouchbaseException as e:
                # Index may already exist
                if "already exists" not in str(e).lower():
                    print(f"[Couchbase] Index warning: {e}")
        
        print("[Couchbase] Database indexes ensured")
    
    @property
    def is_connected(self) -> bool:
        """Check if database is connected."""
        return self._cluster is not None and self._bucket is not None
