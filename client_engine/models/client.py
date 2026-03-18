#!/usr/bin/python
# -*- coding: utf-8 -*-
from __future__ import print_function

__author__ = "jeffreyw"

import functools
import logging
import traceback
import secrets

from typing import Any, Dict

import pendulum
from graphene import ResolveInfo
from pynamodb.attributes import (
    MapAttribute,
    UnicodeAttribute,
    UTCDateTimeAttribute,
    ListAttribute
)
from pynamodb.indexes import AllProjection, LocalSecondaryIndex
from tenacity import retry, stop_after_attempt, wait_exponential

from silvaengine_dynamodb_base import (
    BaseModel,
    delete_decorator,
    insert_update_decorator,
    monitor_decorator,
    resolve_list_decorator,
)
from silvaengine_utility import method_cache
from silvaengine_utility.serializer import Serializer

from ..handlers.config import Config
from ..types.client import ClientType, ClientListType


class ClientExternalIdIndex(LocalSecondaryIndex):
 
    class Meta:
        billing_mode = "PAY_PER_REQUEST"
        # All attributes are projected
        projection = AllProjection()
        index_name = "client_external_id-index"

    partition_key = UnicodeAttribute(hash_key=True)
    client_external_id = UnicodeAttribute(range_key=True)

class ClientModel(BaseModel):
    class Meta(BaseModel.Meta):
        table_name = "ce-clients"

    partition_key = UnicodeAttribute(hash_key=True)
    client_uuid = UnicodeAttribute(range_key=True)
    
    platform = UnicodeAttribute()
    client_external_id = UnicodeAttribute()
    client_secret = UnicodeAttribute(null=True)

    title = UnicodeAttribute()
    description = UnicodeAttribute()
    pages = ListAttribute(of=MapAttribute)

    created_at = UTCDateTimeAttribute()
    updated_at = UTCDateTimeAttribute()

    client_external_id_index = ClientExternalIdIndex()


def purge_cache():
    def actual_decorator(original_function):
        @functools.wraps(original_function)
        def wrapper_function(*args, **kwargs):
            try:
                # Execute original function first
                result = original_function(*args, **kwargs)

                # Then purge cache after successful operation
                from .cache import purge_entity_cascading_cache

                # Get entity keys from kwargs or entity parameter
                entity_keys = {}
                partition_key = args[0].context.get("partition_key") or kwargs.get(
                    "partition_key"
                )

                # Try to get from entity parameter first (for updates)
                entity = kwargs.get("entity")
                if entity:
                    entity_keys["client_uuid"] = getattr(entity, "client_uuid", None)

                # Fallback to kwargs (for creates/deletes)
                if not entity_keys.get("client_uuid"):
                    entity_keys["client_uuid"] = kwargs.get("client_uuid")

                # Only purge if we have the required keys
                if entity_keys.get("client_uuid") and partition_key:
                    purge_entity_cascading_cache(
                        args[0].context.get("logger"),
                        entity_type="client",
                        context_keys={"partition_key": partition_key},
                        entity_keys=entity_keys,
                        cascade_depth=3,
                    )

                return result
            except Exception as e:
                log = traceback.format_exc()
                args[0].context.get("logger").error(log)
                raise e

        return wrapper_function

    return actual_decorator


def create_client_table(logger: logging.Logger) -> bool:
    """Create the Client table if it doesn't exist."""
    if not ClientModel.exists():
        # Create with on-demand billing (PAY_PER_REQUEST)
        ClientModel.create_table(billing_mode="PAY_PER_REQUEST", wait=True)
        logger.info("The Client table has been created.")
    return True


@retry(
    reraise=True,
    wait=wait_exponential(multiplier=1, max=60),
    stop=stop_after_attempt(5),
)
@method_cache(
    ttl=Config.get_cache_ttl(),
    cache_name=Config.get_cache_name("models", "client"),
)
def get_client(partition_key: str, client_uuid: str) -> ClientModel:
    return ClientModel.get(partition_key, client_uuid)


def get_client_count(partition_key: str, client_uuid: str) -> int:
    return ClientModel.count(partition_key, ClientModel.client_uuid == client_uuid)


def get_client_type(
    info: ResolveInfo, client: ClientModel
) -> ClientType:
    try:
        client = client.__dict__["attribute_values"]
        client.pop("client_secret", None)
    except Exception as e:
        log = traceback.format_exc()
        info.context.get("logger").exception(log)
        raise e
    return ClientType(**Serializer.json_normalize(client))


def resolve_client(info: ResolveInfo, **kwargs: Dict[str, Any]) -> ClientType | None:
    partition_key = info.context["partition_key"]
    client = None
    client_uuid = kwargs.get("client_uuid")
    count = get_client_count(partition_key, client_uuid)
    if count == 0:
        return None
    client = get_client(partition_key, client_uuid)
    
    if client is not None:
        if Config.verify_secert:
            if client.client_secret != kwargs.get("client_secret"):
                raise Exception("Invalid client secret")
        return get_client_type(info, client)
    
    return None


@monitor_decorator
@resolve_list_decorator(
    attributes_to_get=["partition_key", "client_uuid"],
    list_type_class=ClientListType,
    type_funct=get_client_type,
)
def resolve_client_list(info: ResolveInfo, **kwargs: Dict[str, Any]) -> Any:
    partition_key = info.context["partition_key"]
    platform = kwargs.get("platform")
    title = kwargs.get("title")
    args = []
    inquiry_funct = ClientModel.scan
    count_funct = ClientModel.count

    if partition_key:
        args = [partition_key, None]
        inquiry_funct = ClientModel.query
          

    the_filters = None
    print(platform)
    print(title)
    if platform:
        the_filters &= ClientModel.platform == platform

    if title:
        the_filters &= ClientModel.title.contains(title)

    if the_filters is not None:
        args.append(the_filters)

    return inquiry_funct, count_funct, args


@insert_update_decorator(
    keys={
        "hash_key": "partition_key",
        "range_key": "client_uuid",
    },
    model_funct=get_client,
    count_funct=get_client_count,
    type_funct=get_client_type,
)
@purge_cache()
def insert_update_client(info: ResolveInfo, **kwargs: Dict[str, Any]) -> None:

    partition_key = info.context["partition_key"]
    client_uuid = kwargs.get("client_uuid")

    if kwargs.get("entity") is None:
        cols = {
            "platform": kwargs.get("platform"),
            "client_external_id": kwargs.get("client_external_id") if kwargs.get("client_external_id") else info.context.get("part_id"),
            "client_secret": secrets.token_urlsafe(32),
            "title": kwargs.get("title"),
            "description": kwargs.get("description"),
            "pages": kwargs.get("pages", []),
            "created_at": pendulum.now("UTC"),
            "updated_at": pendulum.now("UTC"),
        }

        ClientModel(
            partition_key,
            client_uuid,
            **cols,
        ).save()
        return

    client = kwargs.get("entity")
    actions = [
        ClientModel.updated_at.set(pendulum.now("UTC")),
    ]

    field_map = {
        "title": ClientModel.title,
        "description": ClientModel.description,
        "pages": ClientModel.pages,
    }

    for key, field in field_map.items():
        if key in kwargs:
            actions.append(field.set(kwargs[key]))

    client.update(actions=actions)
    return


@delete_decorator(
    keys={
        "hash_key": "partition_key",
        "range_key": "client_uuid",
    },
    model_funct=get_client,
)
@purge_cache()
def delete_client(info: ResolveInfo, **kwargs: Dict[str, Any]) -> bool:

    kwargs["entity"].delete()
    return True
