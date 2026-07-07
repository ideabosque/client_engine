# -*- coding: utf-8 -*-
"""Repository abstraction boundary for dual-backend persistence."""
from __future__ import print_function

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


class EntityRepository(ABC):
    """Backend-neutral contract for a persisted entity."""

    @property
    @abstractmethod
    def entity_type(self) -> str:
        """Return the entity type name."""
        ...

    @abstractmethod
    def get(self, **keys: Any) -> Optional[Dict[str, Any]]:
        """Return one normalized entity dict or None."""
        ...

    @abstractmethod
    def count(self, **keys: Any) -> int:
        """Return matching row count."""
        ...

    @abstractmethod
    def list(self, info: Any, **filters: Any) -> Any:
        """Return the GraphQL list shape for this entity."""
        ...

    @abstractmethod
    def insert_update(self, info: Any, **kwargs: Any) -> Any:
        """Create or update an entity and return the GraphQL type shape."""
        ...

    @abstractmethod
    def delete(self, info: Any, **kwargs: Any) -> bool:
        """Delete one entity."""
        ...


class RepositoryError(Exception):
    """Base exception for repository-level errors."""


class EntityNotFoundError(RepositoryError):
    """Raised when an entity is not found during update/delete."""
