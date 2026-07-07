#!/usr/bin/python
# -*- coding: utf-8 -*-
from __future__ import print_function

__author__ = "jeffreyw"

from typing import Any, Dict

from graphene import ResolveInfo
from silvaengine_utility import method_cache

from ..handlers.config import Config
from ..models.repositories.dispatch import get_repo
from ..types.client import ClientListType, ClientType


def resolve_client(info: ResolveInfo, **kwargs: Dict[str, Any]) -> ClientType | None:
    repo = get_repo("client")
    if hasattr(repo, "resolve_single"):
        return repo.resolve_single(info, **kwargs)
    entity = repo.get(partition_key=info.context["partition_key"], **kwargs)
    return ClientType(**entity) if entity else None


@method_cache(ttl=Config.get_cache_ttl(), cache_name=Config.get_cache_name("queries", "client"))
def resolve_client_list(info: ResolveInfo, **kwargs: Dict[str, Any]) -> ClientListType:
    return get_repo("client").list(info, **kwargs)
