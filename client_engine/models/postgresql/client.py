# -*- coding: utf-8 -*-
"""PostgreSQL SQLAlchemy model for Client."""
from __future__ import print_function

__author__ = "bibow"

from sqlalchemy import Column, Index, String, TIMESTAMP, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import declared_attr

from .base import Base, prefixed_index, prefixed_table


class ClientModel(Base):
    @declared_attr
    def __tablename__(cls) -> str:
        return prefixed_table("clients")

    partition_key = Column(String(128), nullable=False, primary_key=True)
    client_uuid = Column(String, nullable=False, primary_key=True)

    platform = Column(String, nullable=False)
    client_external_id = Column(String, nullable=False)
    client_secret = Column(String, nullable=True)
    title = Column(String, nullable=True)
    description = Column(String, nullable=True)
    pages = Column(JSONB, nullable=True)

    created_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text("NOW()"))
    updated_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text("NOW()"))

    __table_args__ = (
        Index(
            prefixed_index("ix_clients_partition_external_id"),
            "partition_key",
            "client_external_id",
        ),
    )


__all__ = ["ClientModel"]