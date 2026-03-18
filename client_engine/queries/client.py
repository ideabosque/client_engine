#!/usr/bin/python
# -*- coding: utf-8 -*-
from __future__ import print_function

__author__ = "jeffreyw"

from typing import Any, Dict

from graphene import ResolveInfo

from silvaengine_utility import method_cache

from ..handlers.config import Config

from ..models import client
from ..types.client import ClientListType, ClientType


def resolve_client(
    info: ResolveInfo, **kwargs: Dict[str, Any]
) -> ClientType | None:
    return client.resolve_client(info, **kwargs)


@method_cache(ttl=Config.get_cache_ttl(), cache_name=Config.get_cache_name('queries', 'client'))
def resolve_client_list(
    info: ResolveInfo, **kwargs: Dict[str, Any]
) -> ClientListType:
    return client.resolve_client_list(info, **kwargs)