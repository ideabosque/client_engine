# -*- coding: utf-8 -*-
"""PostgreSQL repository for Client."""
from __future__ import print_function

__author__ = "bibow"

import secrets
import traceback
from typing import Any, Dict, Optional

import pendulum
from graphene import ResolveInfo
from silvaengine_utility.serializer import Serializer

from ._base import _get_partition_key, _normalize, _purge_cache
from ....handlers.config import Config
from ....types.client import ClientListType, ClientType
from ...postgresql.client import ClientModel
from ..base import EntityRepository


class ClientPGRepository(EntityRepository):
    @property
    def entity_type(self) -> str:
        return "client"

    def get(self, **keys: Any) -> Optional[Dict[str, Any]]:
        partition_key = keys.get("partition_key")
        client_uuid = keys.get("client_uuid")
        if not partition_key or not client_uuid:
            return None
        row = (
            Config.db_session.query(ClientModel)
            .filter(
                ClientModel.partition_key == partition_key,
                ClientModel.client_uuid == client_uuid,
            )
            .first()
        )
        return _normalize(row) if row else None

    def count(self, **keys: Any) -> int:
        partition_key = keys.get("partition_key")
        client_uuid = keys.get("client_uuid")
        if not partition_key or not client_uuid:
            return 0
        return (
            Config.db_session.query(ClientModel)
            .filter(
                ClientModel.partition_key == partition_key,
                ClientModel.client_uuid == client_uuid,
            )
            .count()
        )

    def resolve_single(self, info: ResolveInfo, **kwargs: Any) -> Optional[ClientType]:
        partition_key = _get_partition_key(info)
        client_uuid = kwargs.get("client_uuid")
        if not client_uuid:
            return None

        row = (
            Config.db_session.query(ClientModel)
            .filter(
                ClientModel.partition_key == partition_key,
                ClientModel.client_uuid == client_uuid,
            )
            .first()
        )
        if row is None:
            return None

        if Config.verify_secert and row.client_secret != kwargs.get("client_secret"):
            raise Exception("Invalid client secret")

        return self.get_type(info, row)

    def list(self, info: ResolveInfo, **filters: Any) -> ClientListType:
        partition_key = _get_partition_key(info)
        page_number = filters.get("page_number", 1) or 1
        limit = filters.get("limit", 10) or 10
        platform = filters.get("platform")
        title = filters.get("title")

        query = Config.db_session.query(ClientModel)
        if partition_key:
            query = query.filter(ClientModel.partition_key == partition_key)
        if platform:
            query = query.filter(ClientModel.platform == platform)
        if title:
            query = query.filter(ClientModel.title.ilike(f"%{title}%"))

        total = query.count()
        rows = (
            query.order_by(ClientModel.updated_at.desc())
            .offset((page_number - 1) * limit)
            .limit(limit)
            .all()
        )
        return ClientListType(
            client_list=[self.get_type(info, row) for row in rows],
            total=total,
            page_number=page_number,
            page_size=limit,
        )

    def insert_update(self, info: ResolveInfo, **kwargs: Any) -> Optional[ClientType]:
        session = Config.db_session
        logger = info.context.get("logger")
        partition_key = _get_partition_key(info)
        client_uuid = kwargs.get("client_uuid")

        try:
            row = None
            if client_uuid:
                row = (
                    session.query(ClientModel)
                    .filter(
                        ClientModel.partition_key == partition_key,
                        ClientModel.client_uuid == client_uuid,
                    )
                    .first()
                )

            if row is None:
                if not client_uuid:
                    import uuid

                    client_uuid = f"{uuid.uuid1().int % (10**20):020d}"
                    kwargs["client_uuid"] = client_uuid
                row = ClientModel(
                    partition_key=partition_key,
                    client_uuid=client_uuid,
                    platform=kwargs.get("platform"),
                    client_external_id=kwargs.get("client_external_id")
                    or info.context.get("part_id"),
                    client_secret=secrets.token_urlsafe(32),
                    title=kwargs.get("title"),
                    description=kwargs.get("description"),
                    pages=kwargs.get("pages", []),
                    created_at=pendulum.now("UTC"),
                    updated_at=pendulum.now("UTC"),
                )
                session.add(row)
            else:
                row.updated_at = pendulum.now("UTC")
                for field in ["title", "description", "pages"]:
                    if field in kwargs:
                        setattr(row, field, kwargs[field])

            session.commit()
            session.refresh(row)
            _purge_cache(
                info,
                entity_type="client",
                entity_keys={"client_uuid": client_uuid},
                context_keys={"partition_key": partition_key},
            )
            return self.get_type(info, row)
        except Exception as e:
            session.rollback()
            if logger:
                logger.error(traceback.format_exc())
            raise e
        finally:
            Config.db_session.remove()

    def delete(self, info: ResolveInfo, **kwargs: Any) -> bool:
        session = Config.db_session
        logger = info.context.get("logger")
        partition_key = _get_partition_key(info)
        client_uuid = kwargs.get("client_uuid")

        try:
            row = (
                session.query(ClientModel)
                .filter(
                    ClientModel.partition_key == partition_key,
                    ClientModel.client_uuid == client_uuid,
                )
                .first()
            )
            if row is not None:
                session.delete(row)
                session.commit()
                _purge_cache(
                    info,
                    entity_type="client",
                    entity_keys={"client_uuid": client_uuid},
                    context_keys={"partition_key": partition_key},
                )
            return True
        except Exception as e:
            session.rollback()
            if logger:
                logger.error(traceback.format_exc())
            raise e
        finally:
            Config.db_session.remove()

    def get_type(self, info: ResolveInfo, row: Any) -> Optional[ClientType]:
        data = _normalize(row)
        if data is None:
            return None
        data.pop("client_secret", None)
        return ClientType(**Serializer.json_normalize(data))


__all__ = ["ClientPGRepository"]