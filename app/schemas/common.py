from datetime import datetime

from pydantic import Field

from app.schemas.base import BaseSchema


class MessageResponse(BaseSchema):
    message: str


class HealthResponse(BaseSchema):
    status: str


class TaskCreate(BaseSchema):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=500)


class TaskUpdate(BaseSchema):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=500)
    completed: bool | None = None


class TaskResponse(BaseSchema):
    id: int
    title: str
    description: str | None
    completed: bool
    owner_id: int | None
    created_at: datetime
