#!/usr/bin/python
# -*- coding: utf-8 -*-
from __future__ import print_function

__author__ = "jeffreyw"

import time
from typing import Any, Dict

from graphene import (
    Boolean,
    DateTime,
    Field,
    Int,
    List,
    ObjectType,
    ResolveInfo,
    String,
)

from .queries.client import resolve_client_list, resolve_client
from .mutations.client import InsertUpdateClient, DeleteClient
from .types.client import ClientType, ClientListType

def type_class():
    return [
        ClientType,
        ClientListType
    ]


class Query(ObjectType):
    ping = String()

    client = Field(
        ClientType,
        client_uuid=String(required=True),
        # platform=String(required=False),
        # client_secret=String(required=False),
        # client_external_id=String(required=False),
    )

    client_list = Field(
        ClientListType,
        platform=String(required=False),
        # client_external_id=String(required=False),
        title=String(required=False),
        page_number=Int(required=False),
        limit=Int(required=False)
    )

    def resolve_ping(self, info: ResolveInfo) -> str:
        return f"Hello at {time.strftime('%X')}!!"

    
    def resolve_client(self, info: ResolveInfo, **kwargs: Dict[str, Any]) -> ClientType | None:
        return resolve_client(info, **kwargs)
    
    def resolve_client_list(self, info: ResolveInfo, **kwargs: Dict[str, Any]) -> ClientListType:
        return resolve_client_list(info, **kwargs)
    
class Mutations(ObjectType):
    insert_update_client = InsertUpdateClient.Field()
    delete_client = DeleteClient.Field()
