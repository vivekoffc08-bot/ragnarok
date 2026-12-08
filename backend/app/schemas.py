from pydantic import BaseModel, Field


class DocumentOut(BaseModel):
    id: str
    filename: str
    status: str
    chunk_count: int
    created_at: str | None = None


class QueryIn(BaseModel):
    question: str = Field(min_length=3, max_length=1500)
    top_k: int | None = Field(default=None, ge=1, le=12)


class SourceOut(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    chunk_index: int
    content: str
    score: float
    semantic_score: float | None = None
    lexical_score: float | None = None


class QueryOut(BaseModel):
    answer: str
    insufficient_evidence: bool
    sources: list[SourceOut]
    trace: dict
