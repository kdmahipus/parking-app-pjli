"""
MongoDB Implementation of the Database Interface.

This module wraps the existing Motor (async MongoDB) driver to conform
to the common DatabaseInterface, allowing seamless switching between
database backends.
"""

import os
from typing import Any, Dict, List, Optional
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase, AsyncIOMotorCollection, AsyncIOMotorCursor

from .interface import DatabaseInterface, CollectionInterface, CursorInterface


class MongoDBCursor(CursorInterface):
    """MongoDB cursor wrapper."""
    
    def __init__(self, cursor: AsyncIOMotorCursor):
        self._cursor = cursor
    
    async def to_list(self, length: Optional[int] = None) -> List[Dict[str, Any]]:
        if length is None:
            length = 10000  # Default max
        return await self._cursor.to_list(length=length)
    
    def sort(self, key_or_list: Any, direction: Optional[int] = None) -> 'MongoDBCursor':
        if direction is not None:
            self._cursor = self._cursor.sort(key_or_list, direction)
        else:
            self._cursor = self._cursor.sort(key_or_list)
        return self
    
    def limit(self, limit: int) -> 'MongoDBCursor':
        self._cursor = self._cursor.limit(limit)
        return self
    
    def skip(self, skip: int) -> 'MongoDBCursor':
        self._cursor = self._cursor.skip(skip)
        return self


class MongoDBCollection(CollectionInterface):
    """MongoDB collection wrapper."""
    
    def __init__(self, collection: AsyncIOMotorCollection):
        self._collection = collection
    
    async def find_one(
        self, 
        filter: Dict[str, Any], 
        projection: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        return await self._collection.find_one(filter, projection)
    
    async def find(
        self, 
        filter: Dict[str, Any], 
        projection: Optional[Dict[str, Any]] = None,
        sort: Optional[List[tuple]] = None,
        limit: Optional[int] = None
    ) -> MongoDBCursor:
        cursor = self._collection.find(filter, projection)
        wrapped = MongoDBCursor(cursor)
        if sort:
            wrapped.sort(sort)
        if limit:
            wrapped.limit(limit)
        return wrapped
    
    async def insert_one(self, document: Dict[str, Any]) -> Any:
        return await self._collection.insert_one(document)
    
    async def insert_many(self, documents: List[Dict[str, Any]]) -> Any:
        return await self._collection.insert_many(documents)
    
    async def update_one(
        self, 
        filter: Dict[str, Any], 
        update: Dict[str, Any],
        upsert: bool = False
    ) -> Any:
        return await self._collection.update_one(filter, update, upsert=upsert)
    
    async def update_many(
        self, 
        filter: Dict[str, Any], 
        update: Dict[str, Any]
    ) -> Any:
        return await self._collection.update_many(filter, update)
    
    async def delete_one(self, filter: Dict[str, Any]) -> Any:
        return await self._collection.delete_one(filter)
    
    async def delete_many(self, filter: Dict[str, Any]) -> Any:
        return await self._collection.delete_many(filter)
    
    async def count_documents(self, filter: Dict[str, Any]) -> int:
        return await self._collection.count_documents(filter)
    
    async def aggregate(self, pipeline: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        cursor = self._collection.aggregate(pipeline)
        return await cursor.to_list(length=10000)


class MongoDBDatabase(DatabaseInterface):
    """MongoDB database implementation."""
    
    def __init__(self, connection_string: str, database_name: str):
        self._connection_string = connection_string
        self._database_name = database_name
        self._client: Optional[AsyncIOMotorClient] = None
        self._db: Optional[AsyncIOMotorDatabase] = None
        self._collections: Dict[str, MongoDBCollection] = {}
    
    async def connect(self) -> None:
        """Establish MongoDB connection."""
        self._client = AsyncIOMotorClient(self._connection_string)
        self._db = self._client[self._database_name]
        print(f"[MongoDB] Connected to database: {self._database_name}")
    
    async def disconnect(self) -> None:
        """Close MongoDB connection."""
        if self._client:
            self._client.close()
            self._client = None
            self._db = None
            self._collections = {}
            print("[MongoDB] Disconnected")
    
    def get_collection(self, name: str) -> MongoDBCollection:
        """Get a MongoDB collection by name."""
        if name not in self._collections:
            if self._db is None:
                raise RuntimeError("Database not connected. Call connect() first.")
            self._collections[name] = MongoDBCollection(self._db[name])
        return self._collections[name]
    
    async def create_indexes(self) -> None:
        """Create MongoDB indexes for the application."""
        if self._db is None:
            raise RuntimeError("Database not connected")
        
        # Users collection indexes
        await self._db.users.create_index("id", unique=True)
        await self._db.users.create_index("email", unique=True)
        await self._db.users.create_index("role")
        await self._db.users.create_index([("first_name", 1), ("last_name", 1)])
        
        # Buildings collection indexes
        await self._db.buildings.create_index("id", unique=True)
        
        # Floors collection indexes
        await self._db.floors.create_index("id", unique=True)
        await self._db.floors.create_index("building_id")
        
        # Parking slots collection indexes
        await self._db.parking_slots.create_index("id", unique=True)
        await self._db.parking_slots.create_index("floor_id")
        await self._db.parking_slots.create_index("building_id")
        
        # Reservations collection indexes
        await self._db.reservations.create_index("id", unique=True)
        await self._db.reservations.create_index("user_id")
        await self._db.reservations.create_index("slot_id")
        await self._db.reservations.create_index("date")
        await self._db.reservations.create_index([("slot_id", 1), ("date", 1)])
        await self._db.reservations.create_index([("user_id", 1), ("date", 1)])
        
        # Vehicles collection indexes
        await self._db.vehicles.create_index("id", unique=True)
        await self._db.vehicles.create_index("user_id")
        await self._db.vehicles.create_index("plate_number")
        
        # Zones collection indexes
        await self._db.zones.create_index("id", unique=True)
        
        # Sessions collection indexes
        await self._db.sessions.create_index("id", unique=True)
        await self._db.sessions.create_index("user_id")
        
        # Notifications collection indexes
        await self._db.notifications.create_index("id", unique=True)
        await self._db.notifications.create_index("user_id")
        await self._db.notifications.create_index([("user_id", 1), ("read", 1)])
        
        # Waitlist collection indexes
        await self._db.waitlist.create_index("id", unique=True)
        await self._db.waitlist.create_index([("user_id", 1), ("date", 1)])
        
        # Building policies indexes
        await self._db.building_policies.create_index("building_id", unique=True)
        
        # Slot registrations indexes
        await self._db.slot_registrations.create_index("id", unique=True)
        await self._db.slot_registrations.create_index([("slot_id", 1), ("status", 1)])
        await self._db.slot_registrations.create_index([("user_id", 1), ("status", 1)])
        
        # Event blocks indexes
        await self._db.event_blocks.create_index("id", unique=True)
        await self._db.event_blocks.create_index([("building_id", 1), ("date", 1)])
        
        # Site content indexes
        await self._db.site_content.create_index("key", unique=True)
        
        # Parking config indexes
        await self._db.parking_config.create_index("key", unique=True)
        
        print("[MongoDB] Database indexes ensured")
    
    @property
    def is_connected(self) -> bool:
        """Check if database is connected."""
        return self._client is not None and self._db is not None
    
    # Direct access to underlying db for backward compatibility during migration
    @property
    def raw_db(self) -> AsyncIOMotorDatabase:
        """Get raw Motor database for legacy code compatibility."""
        if self._db is None:
            raise RuntimeError("Database not connected")
        return self._db
