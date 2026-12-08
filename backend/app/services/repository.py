from functools import lru_cache

from supabase import Client, create_client

from app.config import get_settings


@lru_cache
def db() -> Client:
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_server_key:
        raise RuntimeError("Supabase URL and server secret key are not configured")
    return create_client(settings.supabase_url, settings.supabase_server_key)


def create_document(filename: str, content_hash: str, char_count: int) -> dict:
    response = db().table("documents").insert({
        "filename": filename,
        "content_hash": content_hash,
        "char_count": char_count,
        "status": "processing",
    }).execute()
    return response.data[0]


def insert_chunks(rows: list[dict]) -> None:
    if rows:
        db().table("chunks").insert(rows).execute()


def mark_document(document_id: str, status: str, chunk_count: int = 0, error: str | None = None) -> None:
    db().table("documents").update({
        "status": status,
        "chunk_count": chunk_count,
        "error_message": error,
    }).eq("id", document_id).execute()


def list_documents() -> list[dict]:
    return db().table("documents").select("id,filename,status,chunk_count,created_at").order("created_at", desc=True).execute().data


def delete_document(document_id: str) -> None:
    db().table("documents").delete().eq("id", document_id).execute()


def hybrid_search(query: str, vector: list[float], top_k: int) -> list[dict]:
    response = db().rpc("hybrid_search_chunks", {
        "query_text": query,
        "query_embedding": vector,
        "match_count": top_k,
    }).execute()
    return response.data or []


def reserve_openrouter_request(daily_limit: int) -> dict:
    response = db().rpc("reserve_openrouter_request", {
        "p_daily_limit": daily_limit,
    }).execute()
    if not response.data:
        raise RuntimeError("Could not reserve OpenRouter request quota")
    return response.data[0]
