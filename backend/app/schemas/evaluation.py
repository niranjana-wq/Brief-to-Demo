"""Schema for the Evaluator agent's scores. Computed server-side only —
the client never sends and is never trusted to send these values.
"""

from app.schemas.base import CamelModel


class EvaluationResponse(CamelModel):
    overall: float
    coverage: int
    confidence: int
    completeness: int
