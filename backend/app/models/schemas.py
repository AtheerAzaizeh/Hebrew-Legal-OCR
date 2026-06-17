"""Pydantic request/response schemas."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# --- Auth ---
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: EmailStr
    role: str
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# --- Documents ---
class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    filename: str
    doc_type: str
    mime: str
    lang: str
    status: str
    created_at: datetime


class DocumentDetail(DocumentOut):
    extracted_text: str | None = None
    storage_path: str


# --- Chat ---
class ConversationCreate(BaseModel):
    title: str | None = None


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    title: str
    created_at: datetime


class MessageCreate(BaseModel):
    content: str = Field(min_length=1)
    # When true (default) the assistant grounds its answer in retrieved sources.
    use_rag: bool = True
    # Retrieval scope: "documents" (user files), "law" (knowledge base), or "both".
    scope: Literal["documents", "law", "both"] = "both"
    # "qa" = grounded answer; "analyze" = deep legal/loophole analysis.
    mode: Literal["qa", "analyze"] = "qa"
    # Optional: restrict document retrieval to specific documents.
    document_ids: list[uuid.UUID] | None = None


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    role: str
    content: str
    sources: dict | list | None = None
    created_at: datetime
