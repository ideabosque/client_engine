from graphene import List

from graphene import DateTime, List, ObjectType, String, Field
from silvaengine_dynamodb_base import ListObjectType
from silvaengine_utility import JSONSnakeCase, Serializer

from silvaengine_definitions import AgentLoader, AgentModel, CoordinationLoader, CoordinationModel, ThemeSettingLoader, ThemeSettingModel

AgentModelType = AgentModel.generate_graphql_type()
CoordinationModelType = CoordinationModel.generate_graphql_type()
ThemeSettingType = ThemeSettingModel.generate_graphql_type()

class AgentType(AgentModelType):
    mcp_server_uuids = List(JSONSnakeCase)
    variables = List(JSONSnakeCase)
    
    

class CoordinationType(CoordinationModelType):
    theme = Field(lambda: ThemeSettingType)
    agents = List(JSONSnakeCase)
    @staticmethod
    def resolve_theme(parent, info):
        existing = getattr(parent, "task", None)

        if isinstance(existing, dict):
            return ThemeSettingType(**Serializer.json_normalize(existing))
        elif isinstance(existing, ThemeSettingType):
            return existing

        # Case 2: Need to fetch using DataLoader
        partition_key = info.context["partition_key"]
        theme_uuid = getattr(parent, "theme_uuid", None)

        if not partition_key or not theme_uuid:
            return None

        return (
            ThemeSettingLoader(info=info)
            .load((partition_key, theme_uuid))
            .then(
                lambda theme_setting: (
                    ThemeSettingType(**Serializer.json_normalize(theme_setting))
                    if theme_setting
                    else None
                )
            )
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
        existing = getattr(parent, "agent", None)

        if isinstance(existing, dict):
            return AgentType(**Serializer.json_normalize(existing))
        elif isinstance(existing, AgentType):
            return existing
        
        # Case 2: Need to fetch using DataLoader
        partition_key = info.context["partition_key"]
        agent_uuid = parent.get('agent_uuid', None)

        if not partition_key or not agent_uuid:
            return None

        return (
            AgentLoader(info=info)
            .load((partition_key, agent_uuid))
            .then(
                lambda agent: (
                    AgentType(**Serializer.json_normalize(agent))
                    if agent
                    else None
                )
            )
        )
    
    @staticmethod
    def resolve_coordination(parent, info):
        existing = getattr(parent, "coordination", None)

        if isinstance(existing, dict):
            return AgentType(**Serializer.json_normalize(existing))
        elif isinstance(existing, AgentType):
            return existing

        # Case 2: Need to fetch using DataLoader
        partition_key = info.context["partition_key"]
        coordination_uuid = parent.get('coordination_uuid', None)

        if not partition_key or not coordination_uuid:
            return None

        return (
            CoordinationLoader(info=info)
            .load((partition_key, coordination_uuid))
            .then(
                lambda theme_setting: (
                    CoordinationType(**Serializer.json_normalize(theme_setting))
                    if theme_setting
                    else None
                )
            )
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
