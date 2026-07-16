from graphene import DateTime, Field, List, ObjectType, String
from silvaengine_dynamodb_base import ListObjectType
from silvaengine_utility import JSONSnakeCase, Serializer

from silvaengine_definitions import AgentModel, CoordinationModel, ThemeSettingModel

from ..models.loaders import (
    get_agent_loader,
    get_coordination_loader,
    get_theme_setting_loader,
)

AgentModelType = AgentModel.generate_graphql_type()
CoordinationModelType = CoordinationModel.generate_graphql_type()
ThemeSettingType = ThemeSettingModel.generate_graphql_type()


def _field(parent, name, default=None):
    """Read a field off a resolver parent that may be a dict or an object.

    Pages arrive as plain dicts from both backends, but a caller may hand us an
    already-built type instead.
    """
    if isinstance(parent, dict):
        return parent.get(name, default)
    return getattr(parent, name, default)


def _build(type_class, data):
    """Instantiate a generated GraphQL type from a loaded row.

    Rows carry every column the owning engine stores; graphene rejects keyword
    arguments it has no field for, so drop the extras.
    """
    normalized = Serializer.json_normalize(data)
    fields = type_class._meta.fields
    return type_class(**{k: v for k, v in normalized.items() if k in fields})


def _resolve_reference(parent, info, field_name, uuid_field, get_loader, type_class):
    """Return an already-embedded reference, else load it by uuid."""
    existing = _field(parent, field_name)
    if isinstance(existing, dict):
        return _build(type_class, existing)
    if isinstance(existing, type_class):
        return existing

    partition_key = info.context.get("partition_key")
    uuid = _field(parent, uuid_field)
    if not partition_key or not uuid:
        return None

    return (
        get_loader(info)
        .load((partition_key, uuid))
        .then(lambda row: _build(type_class, row) if row else None)
    )


class AgentType(AgentModelType):
    mcp_server_uuids = List(JSONSnakeCase)
    variables = List(JSONSnakeCase)


class CoordinationType(CoordinationModelType):
    theme = Field(lambda: ThemeSettingType)
    agents = List(JSONSnakeCase)

    @staticmethod
    def resolve_theme(parent, info):
        return _resolve_reference(
            parent,
            info,
            "theme",
            "theme_uuid",
            get_theme_setting_loader,
            ThemeSettingType,
        )


class PageType(ObjectType):
    name = String()
    path = String()
    agent_uuid = String()
    agent = Field(lambda: AgentType)
    coordination_uuid = String()
    coordination = Field(lambda: CoordinationType)

    @staticmethod
    def resolve_agent(parent, info):
        return _resolve_reference(
            parent, info, "agent", "agent_uuid", get_agent_loader, AgentType
        )

    @staticmethod
    def resolve_coordination(parent, info):
        return _resolve_reference(
            parent,
            info,
            "coordination",
            "coordination_uuid",
            get_coordination_loader,
            CoordinationType,
        )


class ClientType(ObjectType):
    partition_key = String()
    client_uuid = String()

    platform = String()
    client_external_id = String()

    title = String()
    description = String()

    pages = List(PageType)

    created_at = DateTime()
    updated_at = DateTime()


class ClientListType(ListObjectType):
    client_list = List(ClientType)
