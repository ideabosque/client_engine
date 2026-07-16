# -*- coding: utf-8 -*-
"""PostgreSQL DataLoaders for entities owned by sibling engines.

A page references an agent (``ai_agent_core_engine``), a coordination
(``ai_coordination_engine``) and, through the coordination, a theme
(``setting_core_engine``).  Those engines own the writes; client_engine only
reads.  In a PostgreSQL deployment every engine shares one database and is
separated by table prefix (see the gateway ``settings.yaml`` manifest), so the
rows are reachable from our own session.

These loaders mirror the contract of the PynamoDB loaders in
``silvaengine_definitions``: ``.load((partition_key, uuid))`` returns a Promise
resolving to a normalized dict, or ``None`` when the row does not exist.

Reads go through textual SQL rather than ORM models on purpose.  Mirroring a
foreign engine's SQLAlchemy model here would duplicate a schema we do not own
and would register those tables on our ``Base.metadata``, where
``initialize_tables`` would then try to create them.
"""
from __future__ import print_function

__author__ = "bibow"

import logging
from typing import Any, Dict, List, Optional, Tuple

from promise import Promise
from promise.dataloader import DataLoader

try:
    from sqlalchemy import bindparam, text
except ImportError:  # pragma: no cover - DynamoDB-only environments
    raise ImportError(
        "SQLAlchemy is required for PostgreSQL backend. "
        "Install with: pip install client-engine[postgresql]"
    )

from ...handlers.config import Config
from .base import _serialize_value

UnionKey = Tuple[str, str]  # (partition_key, model_uuid)


class _ReferenceLoader(DataLoader):
    """Batch-load rows of a foreign, prefixed table by (partition_key, uuid).

    Subclasses declare the table and the uuid column; everything else — the
    batching, the row -> dict normalization and the key ordering — is shared.
    """

    #: Suffix of the foreign table, joined to ``table_prefix``.
    table_suffix: str = ""
    #: Column holding the uuid half of the key.
    uuid_column: str = ""
    #: Extra ``WHERE`` predicates, ANDed onto the key filter.
    extra_where: str = ""

    def __init__(self, info: Any = None, logger: logging.Logger = None, **kwargs: Any):
        super().__init__(**kwargs)
        self.logger = logger or _logger_from(info)

    @property
    def table_prefix(self) -> str:
        raise NotImplementedError

    @property
    def table_name(self) -> str:
        return f"{self.table_prefix}{self.table_suffix}"

    def batch_load_fn(self, keys: List[UnionKey]) -> Promise:
        return Promise.resolve(self._load(keys))

    def _load(self, keys: List[UnionKey]) -> List[Optional[Dict[str, Any]]]:
        unique_keys = list(dict.fromkeys(keys))
        partition_keys = {key[0] for key in unique_keys if key[0]}
        uuids = {key[1] for key in unique_keys if key[1]}

        if not partition_keys or not uuids:
            return [None for _ in keys]

        key_map: Dict[UnionKey, Dict[str, Any]] = {}
        session = Config.db_session
        try:
            statement = text(
                f"SELECT * FROM {self.table_name} "
                f"WHERE partition_key IN :partition_keys "
                f"AND {self.uuid_column} IN :uuids"
                f"{self.extra_where}"
            ).bindparams(
                bindparam("partition_keys", expanding=True),
                bindparam("uuids", expanding=True),
            )
            rows = (
                session.execute(
                    statement,
                    {
                        "partition_keys": list(partition_keys),
                        "uuids": list(uuids),
                    },
                )
                .mappings()
                .all()
            )
        except Exception as exc:
            session.rollback()
            # A failure here must not be mistaken for "the row is absent": that
            # ambiguity is what made this class of bug invisible before.
            self.logger.exception(
                "%s: failed to load %s from %s",
                type(self).__name__,
                sorted(uuids),
                self.table_name,
            )
            raise exc

        for row in rows:
            key = (row["partition_key"], row[self.uuid_column])
            # Several rows may share a key (agents are versioned); the first
            # match wins, consistent with the owning engine's own loader.
            if key not in key_map:
                key_map[key] = {
                    column: _serialize_value(value) for column, value in row.items()
                }

        return [key_map.get(key) for key in keys]


class AgentLoader(_ReferenceLoader):
    """Load the active version of an agent by (partition_key, agent_uuid)."""

    table_suffix = "agents"
    uuid_column = "agent_uuid"
    extra_where = " AND status = 'active'"

    @property
    def table_prefix(self) -> str:
        return Config.AACE_TABLE_PREFIX


class CoordinationLoader(_ReferenceLoader):
    """Load a coordination by (partition_key, coordination_uuid)."""

    table_suffix = "coordinations"
    uuid_column = "coordination_uuid"

    @property
    def table_prefix(self) -> str:
        return Config.ACE_TABLE_PREFIX


class ThemeSettingLoader(_ReferenceLoader):
    """Load a theme setting by (partition_key, theme_uuid)."""

    table_suffix = "theme_settings"
    uuid_column = "theme_uuid"

    @property
    def table_prefix(self) -> str:
        return Config.SCE_TABLE_PREFIX


def _logger_from(info: Any) -> logging.Logger:
    try:
        context = getattr(info, "context", None) or {}
        return context.get("logger") or logging.getLogger(__name__)
    except Exception:
        return logging.getLogger(__name__)


__all__ = ["AgentLoader", "CoordinationLoader", "ThemeSettingLoader"]
