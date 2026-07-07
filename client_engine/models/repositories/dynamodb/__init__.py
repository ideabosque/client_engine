# -*- coding: utf-8 -*-
"""DynamoDB repositories."""
from __future__ import print_function

from typing import Dict

from ..base import EntityRepository


def register_all(registry: Dict[str, EntityRepository]) -> None:
    from .client_repo import ClientRepository

    repo = ClientRepository()
    registry[repo.entity_type] = repo


__all__ = ["register_all"]
