# -*- coding: utf-8 -*-
"""Backend dispatch for the DataLoaders a page's references are read through.

Mirrors ``models/repositories/dispatch.py``: resolvers ask for a loader by
entity type and get one bound to the active backend, so ``types/client.py``
never names a backend.

Loaders are cached per request on ``info.context``.  A DataLoader only batches
the keys handed to the same instance, so building one per resolver call — once
per page — issues one query per page and defeats the point of the loader.
"""
from __future__ import print_function

__author__ = "bibow"

import logging
from typing import Any, Dict

from ..handlers.config import Config

_CONTEXT_KEY = "_client_engine_loaders"


def get_agent_loader(info: Any) -> Any:
    return _get_loader(info, "agent")


def get_coordination_loader(info: Any) -> Any:
    return _get_loader(info, "coordination")


def get_theme_setting_loader(info: Any) -> Any:
    return _get_loader(info, "theme_setting")


def _get_loader(info: Any, entity_type: str) -> Any:
    cache = _loader_cache(info)
    loader = cache.get(entity_type)
    if loader is None:
        loader = _build_loader(info, entity_type)
        cache[entity_type] = loader
    return loader


def _loader_cache(info: Any) -> Dict[str, Any]:
    context = getattr(info, "context", None)
    if not isinstance(context, dict):
        # No request context to hang the cache on (unit tests, direct calls).
        # Batching is lost, correctness is not.
        return {}
    return context.setdefault(_CONTEXT_KEY, {})


def _build_loader(info: Any, entity_type: str) -> Any:
    logger = _logger_from(info)

    if Config.DB_BACKEND == "postgresql":
        from .postgresql import reference_loaders

        loader_class = {
            "agent": reference_loaders.AgentLoader,
            "coordination": reference_loaders.CoordinationLoader,
            "theme_setting": reference_loaders.ThemeSettingLoader,
        }[entity_type]
        return loader_class(info=info, logger=logger)

    from silvaengine_definitions import (
        AgentLoader,
        CoordinationLoader,
        ThemeSettingLoader,
    )

    loader_class = {
        "agent": AgentLoader,
        "coordination": CoordinationLoader,
        "theme_setting": ThemeSettingLoader,
    }[entity_type]
    loader = loader_class(info=info)
    # These loaders forward their constructor args positionally into a
    # signature that leads with `info`, so `self.logger` ends up holding
    # `cache_ttl` (0) and every swallowed exception goes unreported. Assign
    # the logger directly so failures surface until that is fixed upstream.
    loader.logger = logger
    return loader


def _logger_from(info: Any) -> logging.Logger:
    try:
        context = getattr(info, "context", None) or {}
        return context.get("logger") or logging.getLogger(__name__)
    except Exception:
        return logging.getLogger(__name__)


__all__ = [
    "get_agent_loader",
    "get_coordination_loader",
    "get_theme_setting_loader",
]
