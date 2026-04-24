"""
Database Interface - Abstract base class for database operations.

This module defines the common interface that all database implementations
(MongoDB, Couchbase, etc.) must follow. This allows switching databases
via configuration without changing application code.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, TypeVar, Generic

T = TypeVar('T')


class CollectionInterface(ABC):
    """Abstract interface for collection/bucket operations."""
    
    @abstractmethod
    async def find_one(
        self, 
        filter: Dict[str, Any], 
        projection: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        """Find a single document matching the filter."""
        pass
    
    @abstractmethod
    async def find(
        self, 
        filter: Dict[str, Any], 
        projection: Optional[Dict[str, Any]] = None,
        sort: Optional[List[tuple]] = None,
        limit: Optional[int] = None
    ) -> 'CursorInterface':
        """Find documents matching the filter."""
        pass
    
    @abstractmethod
    async def insert_one(self, document: Dict[str, Any]) -> Any:
        """Insert a single document."""
        pass
    
    @abstractmethod
    async def insert_many(self, documents: List[Dict[str, Any]]) -> Any:
        """Insert multiple documents."""
        pass
    
    @abstractmethod
    async def update_one(
        self, 
        filter: Dict[str, Any], 
        update: Dict[str, Any],
        upsert: bool = False
    ) -> Any:
        """Update a single document."""
        pass
    
    @abstractmethod
    async def update_many(
        self, 
        filter: Dict[str, Any], 
        update: Dict[str, Any]
    ) -> Any:
        """Update multiple documents."""
        pass
    
    @abstractmethod
    async def delete_one(self, filter: Dict[str, Any]) -> Any:
        """Delete a single document."""
        pass
    
    @abstractmethod
    async def delete_many(self, filter: Dict[str, Any]) -> Any:
        """Delete multiple documents."""
        pass
    
    @abstractmethod
    async def count_documents(self, filter: Dict[str, Any]) -> int:
        """Count documents matching the filter."""
        pass
    
    @abstractmethod
    async def aggregate(self, pipeline: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Run an aggregation pipeline."""
        pass


class CursorInterface(ABC):
    """Abstract interface for database cursors."""
    
    @abstractmethod
    async def to_list(self, length: Optional[int] = None) -> List[Dict[str, Any]]:
        """Convert cursor results to a list."""
        pass
    
    @abstractmethod
    def sort(self, key_or_list: Any, direction: Optional[int] = None) -> 'CursorInterface':
        """Sort the cursor results."""
        pass
    
    @abstractmethod
    def limit(self, limit: int) -> 'CursorInterface':
        """Limit the number of results."""
        pass
    
    @abstractmethod
    def skip(self, skip: int) -> 'CursorInterface':
        """Skip a number of results."""
        pass


class DatabaseInterface(ABC):
    """Abstract interface for database connections."""
    
    @abstractmethod
    async def connect(self) -> None:
        """Establish database connection."""
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Close database connection."""
        pass
    
    @abstractmethod
    def get_collection(self, name: str) -> CollectionInterface:
        """Get a collection/bucket by name."""
        pass
    
    @abstractmethod
    async def create_indexes(self) -> None:
        """Create necessary indexes for the application."""
        pass
    
    @property
    @abstractmethod
    def is_connected(self) -> bool:
        """Check if database is connected."""
        pass
