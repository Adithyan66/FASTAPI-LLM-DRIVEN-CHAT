from pydantic import BaseModel
from typing import Optional


class ChatRequest(BaseModel):
    message: str


class LLMExtraction(BaseModel):
    intent: str = "unknown"
    country: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    ward: Optional[str] = None
    name: Optional[str] = None
    change_field: Optional[str] = None
    change_value: Optional[str] = None


class Session(BaseModel):
    country: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    ward: Optional[str] = None
    name: Optional[str] = None


class ChatResponse(BaseModel):
    status: str  # "pending", "error", "conflict", "complete"
    message: str
    options: Optional[list[str]] = None
    collected: Optional[dict] = None
