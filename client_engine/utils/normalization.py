# -*- coding: utf-8 -*-
"""Normalization helpers shared across backends."""
from __future__ import print_function

__author__ = "bibow"

from typing import Any

from silvaengine_utility.serializer import Serializer


def normalize_to_json(value: Any) -> Any:
    return Serializer.json_normalize(value)


__all__ = ["normalize_to_json"]