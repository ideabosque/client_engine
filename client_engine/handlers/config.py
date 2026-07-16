# -*- coding: utf-8 -*-
from __future__ import print_function

__author__ = "bibow"

import logging
from typing import Any, Dict, List


class Config:
    """
    Centralized Configuration Class
    Manages shared configuration variables across the application.
    """

    _initialized: bool = False
    _logger: logging.Logger | None = None
    _setting: Dict[str, Any] = {}

    aws_lambda = None
    verify_secert = False
    DB_BACKEND = "dynamodb"
    db_session = None
    # Table prefix for shared PostgreSQL databases
    PG_TABLE_PREFIX: str = "ce_"

    # Prefixes of the sibling engines' tables in the shared PostgreSQL
    # database.  A page references an agent (ai_agent_core_engine), a
    # coordination (ai_coordination_engine) and a theme (setting_core_engine);
    # in PG mode those are read directly from the shared database, so their
    # prefixes must be known here.  The gateway forwards the whole setting
    # dict, so `*_pg_table_prefix` are present alongside our own override.
    AACE_TABLE_PREFIX: str = "aace_"
    ACE_TABLE_PREFIX: str = "ace_"
    SCE_TABLE_PREFIX: str = "sce_"

    # Cache Configuration
    CACHE_TTL = 1800
    CACHE_ENABLED = True

    CACHE_NAMES = {
        "models": "client_engine.models.dynamodb",
        "queries": "client_engine.queries",
    }

    CACHE_ENTITY_CONFIG_DYNAMODB = {
        "client": {
            "module": "client_engine.models.dynamodb.client",
            "model_class": "ClientModel",
            "getter": "get_client",
            "list_resolver": "client_engine.queries.client.resolve_client_list",
            "cache_keys": ["context:partition_key", "key:client_uuid"],
        },
    }
    CACHE_ENTITY_CONFIG_POSTGRESQL: Dict[str, Dict[str, Any]] = {}

    CACHE_RELATIONSHIPS_DYNAMODB: Dict[str, List[Dict[str, str]]] = {}
    CACHE_RELATIONSHIPS_POSTGRESQL: Dict[str, List[Dict[str, str]]] = {}

    @classmethod
    def initialize(cls, logger: logging.Logger, **setting: Dict[str, Any]) -> None:
        """
        Initialize configuration setting.

        Backend selection is driven by ``setting["db_backend"]``:
        - ``dynamodb`` (default): preserves current PynamoDB behavior.
        - ``postgresql``: uses SQLAlchemy scoped session for persistence.
        """
        if cls._initialized:
            return

        try:
            cls._logger = logger
            cls._setting = setting
            cls._set_parameters(setting)
            cls.DB_BACKEND = str(setting.get("db_backend", "dynamodb")).lower()

            if cls.DB_BACKEND == "dynamodb":
                cls._initialize_aws_services(setting)
                cls._initialize_dynamodb_meta(setting)
            elif cls.DB_BACKEND == "postgresql":
                cls.PG_TABLE_PREFIX = str(setting.get("pg_table_prefix", "ce_")).strip()
                cls._set_reference_table_prefixes(setting)
                cls._initialize_db_session(setting)
            else:
                raise ValueError(f"Unknown db_backend: {cls.DB_BACKEND}")

            if setting.get("initialize_tables"):
                cls._initialize_tables(logger)
            cls._initialized = True
            logger.info(
                f"Configuration initialized successfully (db_backend={cls.DB_BACKEND})."
            )
        except Exception as e:
            logger.exception("Failed to initialize configuration.")
            raise e

    @classmethod
    def get_setting(cls) -> Dict[str, Any]:
        """Return the stored setting dict (raises if not initialized)."""
        if not cls._initialized:
            raise RuntimeError("Configuration not initialized")
        return cls._setting

    @classmethod
    def get_logger(cls) -> logging.Logger:
        if cls._logger:
            return cls._logger
        return logging.getLogger()

    @classmethod
    def _set_parameters(cls, setting: Dict[str, Any]) -> None:
        cls.verify_secert = setting.get("verify_secert", False)
        if "cache_enabled" in setting:
            cls.CACHE_ENABLED = setting.get("cache_enabled", True)

    @classmethod
    def _initialize_tables(cls, logger: logging.Logger) -> None:
        if cls.DB_BACKEND == "dynamodb":
            from ..models.dynamodb.utils import initialize_tables

            initialize_tables(logger)
        elif cls.DB_BACKEND == "postgresql":
            from ..models.postgresql.utils import initialize_tables

            initialize_tables(logger, cls.db_session)

    @classmethod
    def _initialize_aws_services(cls, setting: Dict[str, Any]) -> None:
        pass

    @classmethod
    def _initialize_dynamodb_meta(cls, setting: Dict[str, Any]) -> None:
        from silvaengine_dynamodb_base import BaseModel

        if (
            setting.get("region_name")
            and setting.get("aws_access_key_id")
            and setting.get("aws_secret_access_key")
        ):
            BaseModel.Meta.region = setting.get("region_name")
            BaseModel.Meta.aws_access_key_id = setting.get("aws_access_key_id")
            BaseModel.Meta.aws_secret_access_key = setting.get("aws_secret_access_key")

    @classmethod
    def _set_reference_table_prefixes(cls, setting: Dict[str, Any]) -> None:
        for attr, key, default in (
            ("AACE_TABLE_PREFIX", "aace_pg_table_prefix", "aace_"),
            ("ACE_TABLE_PREFIX", "ace_pg_table_prefix", "ace_"),
            ("SCE_TABLE_PREFIX", "sce_pg_table_prefix", "sce_"),
        ):
            setattr(cls, attr, str(setting.get(key) or default).strip())

    @classmethod
    def _initialize_db_session(cls, setting: Dict[str, Any]) -> None:
        from urllib.parse import quote_plus

        from sqlalchemy import create_engine
        from sqlalchemy.orm import scoped_session, sessionmaker

        # Set Base.table_prefix before any models are imported so that
        # declared_attr __tablename__ resolves with the correct prefix.
        from ..models.postgresql.base import Base

        Base.table_prefix = cls.PG_TABLE_PREFIX

        database_url = setting.get("database_url")
        if not database_url:
            password = quote_plus(setting["db_password"])
            database_url = (
                f"postgresql+psycopg2://{setting['db_user']}:{password}"
                f"@{setting['db_host']}:{setting.get('db_port', 5432)}"
                f"/{setting['db_schema']}"
            )

        engine = create_engine(
            database_url,
            pool_recycle=7200,
            pool_size=30,
            max_overflow=20,
            pool_timeout=60,
            pool_pre_ping=True,
            echo=setting.get("db_echo", False),
        )
        cls.db_session = scoped_session(
            sessionmaker(autocommit=False, autoflush=False, bind=engine)
        )

    @classmethod
    def get_cache_entity_config(cls) -> Dict[str, Dict[str, Any]]:
        if cls.DB_BACKEND == "postgresql":
            return cls.CACHE_ENTITY_CONFIG_POSTGRESQL
        return cls.CACHE_ENTITY_CONFIG_DYNAMODB

    @classmethod
    def get_cache_name(cls, module_type: str, model_name: str) -> str:
        base_name = cls.CACHE_NAMES.get(module_type, f"client_engine.{module_type}")
        return f"{base_name}.{model_name}"

    @classmethod
    def get_cache_ttl(cls) -> int:
        return cls.CACHE_TTL

    @classmethod
    def is_cache_enabled(cls) -> bool:
        return cls.CACHE_ENABLED

    @classmethod
    def get_cache_relationships(cls) -> Dict[str, List[Dict[str, str]]]:
        if cls.DB_BACKEND == "postgresql":
            return cls.CACHE_RELATIONSHIPS_POSTGRESQL
        return cls.CACHE_RELATIONSHIPS_DYNAMODB

    @classmethod
    def get_entity_children(cls, entity_type: str) -> List[Dict[str, str]]:
        return cls.get_cache_relationships().get(entity_type, [])