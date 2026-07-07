# -*- coding: utf-8 -*-
"""Shared helpers for DynamoDB repositories."""
from __future__ import print_function

from typing import Any, Dict

from silvaengine_utility.serializer import Serializer


def normalize_model(model: Any) -> Dict[str, Any] | None:
    """Convert a PynamoDB model instance to a normalized dict."""
    if model is None:
        return None
    if hasattr(model, "attribute_values"):
        return Serializer.json_normalize(model.attribute_values)
    if isinstance(model, dict):
        return Serializer.json_normalize(model)
    return Serializer.json_normalize(model)
