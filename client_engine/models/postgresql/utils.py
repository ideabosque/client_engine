# -*- coding: utf-8 -*-
"""PostgreSQL table initialization."""
from __future__ import print_function

__author__ = "bibow"

import logging
from typing import Any

from .base import Base


def initialize_tables(logger: logging.Logger, db_session: Any) -> None:
    """Create PostgreSQL tables for imported models.

    After table creation, Row-Level Security (RLS) policies are applied
    to all partition-keyed tables to enforce tenant isolation.
    """
    # Import the model so its SQLAlchemy class registers with Base.metadata.
    from . import client  # noqa: F401

    engine = db_session.get_bind()
    Base.metadata.create_all(bind=engine, checkfirst=True)
    logger.info("PostgreSQL tables initialized (create_all with checkfirst=True).")

    # Apply Row-Level Security policies on all partition-keyed tables.
    try:
        from ...utils.rls import create_rls_policies

        create_rls_policies(engine)
        logger.info("PostgreSQL RLS policies applied.")
    except Exception as e:
        logger.warning(f"RLS policy creation skipped: {e}")