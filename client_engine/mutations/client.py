# -*- coding: utf-8 -*-
from __future__ import print_function

__author__ = "bibow"

import traceback
from typing import Any, Dict

from graphene import Boolean, Field, Mutation, String

from silvaengine_utility import JSONCamelCase

from ..models.client import delete_client, insert_update_client
from ..types.client import ClientType


class InsertUpdateClient(Mutation):
    client = Field(ClientType)
    
    class Arguments:
        client_uuid = String(required=False)
        platform = String(required=True)
        client_external_id = String(required=False)
        title = String(required=False)
        description = String(required=False)
        pages = JSONCamelCase(required=False)

    @staticmethod
    def mutate(
        root: Any, info: Any, **kwargs: Dict[str, Any]
    ) -> "InsertUpdateClient":
        try:
            client = insert_update_client(info, **kwargs)
        except Exception as e:
            log = traceback.format_exc()
            info.context.get("logger").error(log)
            raise e

        return InsertUpdateClient(client=client)


class DeleteClient(Mutation):
    ok = Boolean()

    class Arguments:
        client_uuid = String(required=True)

    @staticmethod
    def mutate(root: Any, info: Any, **kwargs: Dict[str, Any]) -> "DeleteClient":
        try:
            ok = delete_client(info, **kwargs)
        except Exception as e:
            log = traceback.format_exc()
            info.context.get("logger").error(log)
            raise e

        return DeleteClient(ok=ok)
