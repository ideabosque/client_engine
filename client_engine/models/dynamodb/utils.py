# -*- coding: utf-8 -*-
from __future__ import print_function

import logging


def initialize_tables(logger: logging.Logger) -> None:
    """Initialize all DynamoDB tables for the Client Engine."""
    from .client import create_client_table

    create_client_table(logger)