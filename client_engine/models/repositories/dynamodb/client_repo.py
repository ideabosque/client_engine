# -*- coding: utf-8 -*-
"""DynamoDB repository for Client."""
from __future__ import print_function

from typing import Any, Dict, Optional

from ..base import EntityRepository
from ._base import normalize_model
from ...dynamodb import client as client_model


class ClientRepository(EntityRepository):
    @property
    def entity_type(self) -> str:
        return "client"

    def get(self, **keys: Any) -> Optional[Dict[str, Any]]:
        partition_key = keys.get("partition_key")
        client_uuid = keys.get("client_uuid")
        if not partition_key or not client_uuid:
            return None
        if client_model.get_client_count(partition_key, client_uuid) == 0:
            return None
        return normalize_model(client_model.get_client(partition_key, client_uuid))

    def count(self, **keys: Any) -> int:
        partition_key = keys.get("partition_key")
        client_uuid = keys.get("client_uuid")
        if not partition_key or not client_uuid:
            return 0
        return client_model.get_client_count(partition_key, client_uuid)

    def list(self, info: Any, **filters: Any) -> Any:
        return client_model.resolve_client_list(info, **filters)

    def insert_update(self, info: Any, **kwargs: Any) -> Any:
        return client_model.insert_update_client(info, **kwargs)

    def delete(self, info: Any, **kwargs: Any) -> bool:
        return client_model.delete_client(info, **kwargs)

    def resolve_single(self, info: Any, **kwargs: Any) -> Any:
        return client_model.resolve_client(info, **kwargs)
