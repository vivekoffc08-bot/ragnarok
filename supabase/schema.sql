-- Run once in the Supabase SQL editor. Embedding dimension matches .env.example (1024).
create extension if not exists vector with schema extensions;

create table if not exists public.documents (
  id uuid primary key default gen_random_uuid(),
  filename text not null,
  content_hash text not null,
  char_count integer not null check (char_count >= 0),
  chunk_count integer not null default 0,
  status text not null default 'processing' check (status in ('processing','ready','failed')),
  error_message text,
  created_at timestamptz not null default now()
);

create table if not exists public.chunks (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references public.documents(id) on delete cascade,
  chunk_index integer not null check (chunk_index >= 0),
  content text not null,
  start_char integer not null,
  end_char integer not null,
  embedding extensions.vector(1024) not null,
  embedding_model text not null,
  fts tsvector generated always as (to_tsvector('english', content)) stored,
  created_at timestamptz not null default now(),
  unique(document_id, chunk_index)
);

create index if not exists chunks_embedding_hnsw
  on public.chunks using hnsw (embedding extensions.vector_cosine_ops);
create index if not exists chunks_fts_gin on public.chunks using gin (fts);
create index if not exists chunks_document_id_idx on public.chunks(document_id);

-- One shared UTC-day budget for every embedding and chat call made through OpenRouter.
create table if not exists public.openrouter_daily_usage (
  usage_date date primary key,
  request_count integer not null check (request_count >= 0),
  updated_at timestamptz not null default now()
);
alter table public.openrouter_daily_usage enable row level security;
revoke all on public.openrouter_daily_usage from anon, authenticated;
grant all on public.openrouter_daily_usage to service_role;

create or replace function public.reserve_openrouter_request(p_daily_limit integer default 10)
returns table (allowed boolean, used integer, resets_at timestamptz)
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_day date := (now() at time zone 'UTC')::date;
  v_used integer;
  v_reset timestamptz := ((v_day + 1)::timestamp at time zone 'UTC');
begin
  if p_daily_limit < 1 or p_daily_limit > 50 then
    raise exception 'p_daily_limit must be between 1 and 50';
  end if;

  insert into public.openrouter_daily_usage as daily (usage_date, request_count)
  values (v_day, 1)
  on conflict (usage_date) do update
    set request_count = daily.request_count + 1,
        updated_at = now()
    where daily.request_count < p_daily_limit
  returning request_count into v_used;

  if v_used is null then
    select request_count into v_used
    from public.openrouter_daily_usage
    where usage_date = v_day;
    return query select false, v_used, v_reset;
  else
    return query select true, v_used, v_reset;
  end if;
end;
$$;
revoke execute on function public.reserve_openrouter_request(integer) from public, anon, authenticated;
grant execute on function public.reserve_openrouter_request(integer) to service_role;

-- Reciprocal rank fusion combines independently ranked semantic and lexical candidates.
create or replace function public.hybrid_search_chunks(
  query_text text,
  query_embedding extensions.vector(1024),
  match_count integer default 8
)
returns table (
  chunk_id uuid,
  document_id uuid,
  filename text,
  chunk_index integer,
  content text,
  score double precision,
  semantic_score double precision,
  lexical_score double precision
)
language sql stable
set search_path = public, extensions
as $$
  with semantic as (
    select c.id, c.document_id, c.chunk_index, c.content,
           1 - (c.embedding <=> query_embedding) as sim,
           row_number() over (order by c.embedding <=> query_embedding) as rnk
    from public.chunks c
    join public.documents d on d.id = c.document_id
    where d.status = 'ready'
    order by c.embedding <=> query_embedding
    limit greatest(match_count * 4, 20)
  ), lexical as (
    select c.id, c.document_id, c.chunk_index, c.content,
           ts_rank_cd(c.fts, websearch_to_tsquery('english', query_text)) as lex,
           row_number() over (order by ts_rank_cd(c.fts, websearch_to_tsquery('english', query_text)) desc) as rnk
    from public.chunks c
    join public.documents d on d.id = c.document_id
    where d.status = 'ready'
      and c.fts @@ websearch_to_tsquery('english', query_text)
    order by lex desc
    limit greatest(match_count * 4, 20)
  ), fused as (
    select coalesce(s.id, l.id) as id,
           coalesce(s.document_id, l.document_id) as document_id,
           coalesce(s.chunk_index, l.chunk_index) as chunk_index,
           coalesce(s.content, l.content) as content,
           s.sim, l.lex,
           coalesce(1.0 / (60 + s.rnk), 0) + coalesce(1.0 / (60 + l.rnk), 0) as rrf
    from semantic s full outer join lexical l on l.id = s.id
  )
  select f.id, f.document_id, d.filename, f.chunk_index, f.content,
         (f.rrf * 30.0)::double precision, f.sim::double precision, f.lex::double precision
  from fused f join public.documents d on d.id = f.document_id
  order by f.rrf desc
  limit greatest(1, least(match_count, 20));
$$;

-- The backend uses Supabase's Secret key (or legacy service_role key). Never expose it in browser code.
-- The demo key protects API routes; RLS is defense in depth for direct client access.
alter table public.documents enable row level security;
alter table public.chunks enable row level security;
revoke all on public.documents, public.chunks from anon, authenticated;
grant all on public.documents, public.chunks to service_role;
revoke execute on function public.hybrid_search_chunks(text, extensions.vector, integer) from public, anon, authenticated;
grant execute on function public.hybrid_search_chunks(text, extensions.vector, integer) to service_role;
