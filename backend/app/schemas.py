from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ConversationCreate(BaseModel):
    title: str = Field(default="New conversation", min_length=1, max_length=200)


class MessageRead(BaseModel):
    id: str
    role: str
    content: str
    metadata_json: dict
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationRead(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ConversationDetail(ConversationRead):
    messages: list[MessageRead]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=20_000)
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    conversation_id: str
    message: MessageRead
    tool: str | None = None


class ToolInvokeRequest(BaseModel):
    conversation_id: str | None = None
    arguments: dict = Field(default_factory=dict)
    approval: bool = False


class ToolDefinition(BaseModel):
    name: str
    description: str
    permission: Literal["read-only", "network", "mutating"]
    input_schema: dict
