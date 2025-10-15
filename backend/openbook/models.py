"""Pydantic models shared across CLI and API."""

from __future__ import annotations

from typing import Sequence

from pydantic import BaseModel, Field


class ParagraphRange(BaseModel):
    start: int = Field(..., ge=0)
    end: int = Field(..., ge=0)


class SearchRequest(BaseModel):
    q: str = Field(..., min_length=1)
    k: int | None = Field(None, ge=1, le=50)


class SearchHit(BaseModel):
    paper_id: str
    paper_title: str
    source_path: str
    chunk_index: int
    range: ParagraphRange
    excerpt: str
    score: float


class SearchResponse(BaseModel):
    query: str
    results: Sequence[SearchHit]


class PaperMetadata(BaseModel):
    paper_id: str
    paper_title: str
    source_path: str


class PaperText(BaseModel):
    paper_id: str
    paper_title: str
    paragraphs: list[str]
