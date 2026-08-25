"""Schemas for the attempt lifecycle: POST /attempts (submit a requirement,
runs the full pipeline) and the approve/reject decision responses.

Note: POST /attempts itself is multipart/form-data (email, requirementText,
optional file) rather than a JSON body, since it accepts a file upload —
see routers/attempts.py, which reads those as Form()/File() params directly
rather than through a request schema.
"""

from uuid import UUID

from app.schemas.base import CamelModel
from app.schemas.category import CategoryResponse
from app.schemas.evaluation import EvaluationResponse
from app.schemas.item import ItemResponse
from app.schemas.module import ModuleResponse


class AttemptResponse(CamelModel):
    attempt_id: UUID
    agent_name: str
    agent_tagline: str
    input_label: str
    modules: list[ModuleResponse]
    categories: list[CategoryResponse]
    items: list[ItemResponse]
    evaluation: EvaluationResponse
    generation_ms: int
    trials_used: int
    trials_remaining: int


class DecisionResponse(CamelModel):
    attempt_id: UUID
    status: str
    trials_used: int
    trials_remaining: int
    trials_exhausted: bool
