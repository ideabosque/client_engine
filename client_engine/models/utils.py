# -*- coding: utf-8 -*-
from __future__ import print_function

__author__ = "bibow"

import logging

def _initialize_tables(logger: logging.Logger) -> None:
    """Initialize all DynamoDB tables for the AI Coordination Engine."""
    from .client import create_client_table

    create_client_table(logger)
