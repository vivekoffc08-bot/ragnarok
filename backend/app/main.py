import hashlib
import io
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pypdf import PdfReader

from app.config import get_settings
from app.schemas import DocumentOut, QueryIn, QueryOut, SourceOut
from app.services.chunking import chunk_text, clean_text
from app.services.providers import (
    OpenRouterDailyLimitReached, embed_text, embed_texts, generate_grounded_answer,
)
from app.services.repository import (
    create_document, delete_document, hybrid_search, insert_chunks,
    list_documents, mark_document,
)


def daily_limit_http_exception(exc: OpenRouterDailyLimitReached) -> HTTPException:
    from datetime import datetime, timezone

    try:
        reset_at = datetime.fromisoformat(exc.resets_at.replace("Z", "+00:00"))
        retry_after = max(1, int((reset_at - datetime.now(timezone.utc)).total_seconds()))
    except (TypeError, ValueError):
        retry_after = 3600
    return HTTPException(429, str(exc), headers={"Retry-After": str(retry_after)})


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield


app = FastAPI(title="Ragnarok RAG API", version="0.1.0", lifespan=lifespan)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-App-Key"],
)


@app.middleware("http")
async def require_demo_key(request: Request, call_next):
    key = get_settings().app_access_key
    if key and request.url.path != "/health" and request.method != "OPTIONS" and request.headers.get("x-app-key") != key:
        return JSONResponse(
            status_code=401, content={"detail": "Enter the demo access key to continue."}
        )
    return await call_next(request)


def extract_file(filename: str, raw: bytes) -> str:
    suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if suffix == "pdf":
        try:
            reader = PdfReader(io.BytesIO(raw), strict=False)
            if reader.is_encrypted:
                raise HTTPException(422, "Password-protected PDFs are not supported.")
            return "\n\n".join(page.extract_text(extraction_mode="layout") or "" for page in reader.pages)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(422, "The PDF could not be parsed. Check that it is a valid, text-based PDF.") from exc
    if suffix in {"md", "txt"}:
        return raw.decode("utf-8-sig", errors="replace")
    raise HTTPException(415, "Supported formats: PDF, Markdown, and TXT.")


@app.get("/health")
def health():
    return {"status": "ok", "service": "ragnarok-api"}


@app.get("/api/documents", response_model=list[DocumentOut])
def documents():
    return list_documents()


@app.post("/api/documents", response_model=DocumentOut)
def upload_document(file: UploadFile = File(...)):
    filename = (file.filename or "upload").replace("\\", "/").split("/")[-1][:180]
    raw = file.file.read(get_settings().max_upload_mb * 1024 * 1024 + 1)
    if not raw or len(raw) > get_settings().max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File must be between 1 byte and {get_settings().max_upload_mb} MB.")
    text = clean_text(extract_file(filename, raw))
    if len(text) < 40:
        raise HTTPException(422, "No usable text found. Scanned PDFs need OCR before upload.")
    chunks = chunk_text(text, get_settings().chunk_size, get_settings().chunk_overlap)
    if not chunks:
        raise HTTPException(422, "No text chunks could be created.")
    digest = hashlib.sha256(raw).hexdigest()
    doc = create_document(filename, digest, len(text))
    try:
        embeddings = []
        # Batch to stay well below OpenRouter's free-model request limits on uploads.
        for start in range(0, len(chunks), 32):
            batch = chunks[start:start + 32]
            embeddings.extend(embed_texts([chunk["content"] for chunk in batch]))
        rows = []
        for index, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=True)):
            rows.append({
                "document_id": doc["id"],
                "chunk_index": index,
                "content": chunk["content"],
                "start_char": chunk["start_char"],
                "end_char": chunk["end_char"],
                "embedding": embedding,
                "embedding_model": get_settings().embedding_model,
            })
        insert_chunks(rows)
        mark_document(doc["id"], "ready", len(rows))
        return {**doc, "status": "ready", "chunk_count": len(rows)}
    except OpenRouterDailyLimitReached as exc:
        mark_document(doc["id"], "failed", 0, str(exc)[:500])
        raise daily_limit_http_exception(exc) from exc
    except Exception as exc:
        mark_document(doc["id"], "failed", 0, str(exc)[:500])
        raise HTTPException(502, "Document processing failed. Check API configuration and server logs.") from exc


@app.delete("/api/documents/{document_id}")
def remove_document(document_id: str):
    delete_document(document_id)
    return {"deleted": True}


@app.post("/api/query", response_model=QueryOut)
def query(payload: QueryIn):
    started = time.perf_counter()
    marks: dict[str, float] = {}
    t = time.perf_counter()
    try:
        vector = embed_text(payload.question, query=True)
    except OpenRouterDailyLimitReached as exc:
        raise daily_limit_http_exception(exc) from exc
    marks["embed_ms"] = round((time.perf_counter() - t) * 1000, 1)
    t = time.perf_counter()
    candidates = hybrid_search(payload.question, vector, payload.top_k or get_settings().retrieval_top_k)
    marks["hybrid_retrieval_ms"] = round((time.perf_counter() - t) * 1000, 1)
    sources = [
        SourceOut(
            chunk_id=str(row["chunk_id"]), document_id=str(row["document_id"]),
            filename=row["filename"], chunk_index=row["chunk_index"], content=row["content"],
            score=float(row["score"]), semantic_score=float(row["semantic_score"]) if row.get("semantic_score") is not None else None,
            lexical_score=float(row["lexical_score"]) if row.get("lexical_score") is not None else None,
        ) for row in candidates
    ]
    threshold = get_settings().min_relevance_score
    # RRF controls ranking; the semantic floor / lexical hit is the weak-evidence gate.
    supported = [source.model_dump() for source in sources
                 if (source.semantic_score is not None and source.semantic_score >= threshold)
                 or (source.lexical_score is not None and source.lexical_score > 0)]
    used = supported[:6]
    if not used:
        answer = "I couldn't find enough relevant evidence in the uploaded documents to answer that confidently. Try a more specific question or upload a relevant source."
        marks["generation_ms"] = 0
        insufficient = True
    else:
        t = time.perf_counter()
        try:
            answer = generate_grounded_answer(payload.question, used)
        except OpenRouterDailyLimitReached as exc:
            raise daily_limit_http_exception(exc) from exc
        marks["generation_ms"] = round((time.perf_counter() - t) * 1000, 1)
        insufficient = "couldn't find enough" in answer.lower() or "do not contain enough" in answer.lower()
    marks["total_ms"] = round((time.perf_counter() - started) * 1000, 1)
    display_sources = [SourceOut.model_validate(row) for row in used] if used else sources[:4]
    return QueryOut(
        answer=answer,
        insufficient_evidence=insufficient,
        # Keep displayed S1..Sn labels aligned with the exact context sent to the LLM.
        sources=display_sources,
        trace={"embedding_model": get_settings().embedding_model,
               "chat_model": get_settings().openrouter_chat_model,
               "retrieved_count": len(sources), "context_count": len(supported),
               "semantic_threshold": threshold, "timings": marks},
    )
