# Deploy Ragnarok today

Deployment is ready after you create/connect the accounts and set private credentials. Never commit `.env` files or paste service-role/API keys into chat.

## Credentials and accounts

1. **Supabase:** project URL and server-side Secret key (`sb_secret_…`) from Project Settings → API Keys; run the updated `supabase/schema.sql` in SQL Editor (including the daily quota function). Keep the secret key private. If your project only shows legacy keys, the `service_role` key is supported too. Supabase stores vectors but does not create the embeddings.
   - This schema now uses 1024-dimensional vectors. If you already ran an earlier 768-dimensional schema, `create table if not exists` will not change it; pause and migrate/reset the empty demo tables before indexing documents.
2. **OpenRouter:** create one API key for both embeddings and chat. Retrieval uses [NVIDIA Nemotron 3.5 Embed 1B](https://openrouter.ai/nvidia/nemotron-3.5-embed-1b:free); answer generation uses [Google Gemma 4 31B](https://openrouter.ai/google/gemma-4-31b-it:free). The application enforces a shared 10-request daily cap across these calls.
3. **Render:** connect this repository and create a Blueprint from the root `render.yaml`; it defines an API Web Service and a Static Site.
4. **Secrets:** enter `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, and `OPENROUTER_API_KEY`; set `APP_ACCESS_KEY` to a long random value (generate one with `openssl rand -hex 32`). The blueprint uses `https://ragnarok-web.onrender.com` and `https://ragnarok-api.onrender.com` as the expected frontend/API origins. If Render assigns different domains, update `CORS_ORIGINS` on the API and `VITE_API_BASE_URL` on the static site, then redeploy.

## API service settings

- Root directory: `02-interview-prep/rag-project/backend` (set by the blueprint)
- Runtime: Python
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health check path: `/health`
- Environment: enter Supabase URL and Secret key, OpenRouter key, and a random `APP_ACCESS_KEY`; verify `CORS_ORIGINS` matches the static-site domain.

## Static site settings

- Root directory: `02-interview-prep/rag-project/frontend` (set by the blueprint)
- Build command: `npm ci && npm run build` (use `npm install` first if no lockfile has been generated)
- Publish directory: `dist`
- Environment variable: `VITE_API_BASE_URL=https://ragnarok-api.onrender.com` (change if Render gives the API a different domain)
- Update API `CORS_ORIGINS` to the static site URL, then redeploy the API.

## Before sharing the demo

- Confirm `/health` responds and the frontend loads.
- Upload a small text PDF or Markdown file, ask an answerable question, and inspect the exact evidence panel.
- Ask a question absent from the corpus and confirm the UI abstains.
- Delete the document and confirm its row/chunks disappear.
- Check that no secrets appear in the browser bundle, git diff, or repository history.
- Set a non-empty access key and confirm requests without it are rejected.
- Confirm CORS permits only your frontend domain.

## OpenRouter free-tier quota

The app-level counter allows 10 total OpenRouter calls each UTC day across embedding and answer generation, leaving headroom under OpenRouter's current free-model cap of 50 daily requests for accounts below its credit threshold. The same OpenRouter account may be used by other applications, so their requests also count against OpenRouter's account-level cap. Free model endpoints can be rate-limited or temporarily unavailable.

## Free-tier trade-off

Render documents that free web services spin down after 15 minutes idle and their local filesystem is ephemeral; Supabase is the persistent database for this app. A wake-up can take around a minute. Free instances are documented for hobby/testing, not production use. Check the current quotas in your account before relying on them.

## References

- [Render free instance details](https://render.com/docs/free)
- [OpenRouter embeddings API](https://openrouter.ai/docs/api/api-reference/embeddings/submit-an-embedding-request)
- [OpenRouter free-model limits](https://openrouter.ai/docs/api_reference/limits)
- [OpenRouter Gemma 4 31B free model](https://openrouter.ai/google/gemma-4-31b-it:free)
- [Supabase vector columns](https://supabase.com/docs/guides/ai/vector-columns)
