"""Shared Pydantic base: every response is auto-aliased snake_case → camelCase
so the JSON on the wire matches what the existing JS frontend expects
(agentName, categoryId, moduleId, attachedFileName, ...) without hand-writing
an alias on every field.
"""

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)
