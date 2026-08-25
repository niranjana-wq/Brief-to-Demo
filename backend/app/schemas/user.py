"""Schemas for POST /leads — the email-capture step before the requirement
flow starts.
"""

from uuid import UUID

from pydantic import EmailStr

from app.schemas.base import CamelModel


class LeadCreateRequest(CamelModel):
    email: EmailStr


class LeadResponse(CamelModel):
    user_id: UUID
    email: str
    trials_used: int
    trials_remaining: int
    can_attempt: bool
