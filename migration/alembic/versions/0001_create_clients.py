# -*- coding: utf-8 -*-
"""Create clients table (partition-keyed, RLS-enabled)

Revision ID: 0001
Revises: None
Create Date: 2026-07-06 00:02:00.000000
"""
from __future__ import print_function

__author__ = "bibow"

import os

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '0001'
down_revision = None
branch_labels = None
depends_on = None

# Read the table prefix from env (same resolution as env.py)
_PREFIX = os.environ.get("PG_TABLE_PREFIX", "ce_")


def upgrade() -> None:
    op.create_table(
        f"{_PREFIX}clients",
        sa.Column("partition_key", sa.String(128), nullable=False, primary_key=True),
        sa.Column("client_uuid", sa.String(), nullable=False, primary_key=True),
        sa.Column("platform", sa.String(), nullable=False),
        sa.Column("client_external_id", sa.String(), nullable=False),
        sa.Column("client_secret", sa.String(), nullable=True),
        sa.Column("title", sa.String(), nullable=True),
        sa.Column("description", sa.String(), nullable=True),
        sa.Column("pages", postgresql.JSONB, nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
    )
    op.create_index(
        f"{_PREFIX}ix_clients_partition_external_id",
        f"{_PREFIX}clients",
        ["partition_key", "client_external_id"],
    )


def downgrade() -> None:
    op.drop_index(
        f"{_PREFIX}ix_clients_partition_external_id",
        table_name=f"{_PREFIX}clients",
    )
    op.drop_table(f"{_PREFIX}clients")