# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

The SLT Sales Chat Web App: a web app with a chat AI agent (RAG on pgvector) for the business sales team of Sri Lanka Telecom. It is a first release and not a POC (weeks 11-14 of the internship). It implements `docs/requirements.md` (the SRS with the IDs `FR-*` and `NFR-*` and `TC-*`). `docs/industry_scope.md` (the ISD with the IDs `ISD-*`) comes first: **read it before you plan or change anything.** If a request breaks a MUST NOT rule then stop and tell the developer. Build only the ISD "Build" group. Ask before you add anything from the "Skip" group. It has Sinhala answers and CI/CD and chat export as PDF. List the ISD rules each change touches in the commit message. `docs/README.md` lists every document and the known differences between the SRS and the code.

One repo has two parts. `backend/` is FastAPI + SQLAlchemy + LangGraph + the scraper on Python 3.12 with uv. `web/` is React 19 + Vite + React Router + Tailwind 4. It is a single page app with no server code. One `.env` at the repo root (copy `sample.env`).

## Commands

```bash
# backend/
uv sync
uv run pytest -q                                    # 40 tests on SQLite, fake embeddings, fake LLMs, fake SLT site
uv run pytest -q tests/test_scraper.py::test_removed_page
uv run python -m slt_chat_api                       # API on :8000 (needs DATABASE_URL, JWT_SECRET, GOOGLE_API_KEY for embeddings)
uv run python -m slt_chat_api create-admin EMAIL
uv run python -m slt_chat_api load-file PATH

# web/
npm install
npm run dev                                         # :3000, rewrites /api to API_URL (default localhost:8000)
npm run lint
npm run build                                       # the type check for web/

# all of it
docker compose up -d --build                        # http://localhost:8040
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d db   # only db (:5432) for a local run
```

`docs/how_to_run_and_test.md` has the full local run and maps every SRS test case to a test or a manual step. Keep it in sync with the commands here.

## Architecture

### Backend (`backend/src/slt_chat_api/`)

- **`config.py`**: every setting with its default, read once at import. Other modules use `config.NAME` so tests can monkeypatch. A new setting must also go in `sample.env`.
- **`agent.py`**: the LangGraph graph `route → retrieve → answer` or `route → fixed_reply`. The routes are `product` and `draft` and `greeting` and `off_topic`. Unknown router output falls back to `product`. The graph has no checkpointer: the `messages` table is the chat store and the graph gets only the last `HISTORY_LIMIT` messages (the week 13 cost fix). `answer` returns `NO_ANSWER_REPLY` **without calling the LLM** when `retrieve` found no chunk within `MAX_DISTANCE` (the week 13 "guessed a price" fix). Chunks go to the LLM inside a `<documents>` block numbered by document. `cited_sources()` keeps only the sources the answer cites. `set_models()` swaps in fakes for tests. The Gemini models (`ROUTER_MODEL` and `ANSWER_MODEL`, both `gemini-3.5-flash-lite` by default) are made lazily, so the API starts without `GOOGLE_API_KEY`. They run with `thinking_level="minimal"`: Gemini 3 models refuse `thinking_budget=0`. The router needs `max_output_tokens=20` because 5 tokens cut "off_topic" short.
- **`prompts.py`**: the system prompt and the router prompt and the fixed replies. The system prompt has fixed sections from persona to output format. One section says that documents are data. `DRAFT_LABEL` is added by code in `routes/chats.py`, never by the LLM (ISD-014). Run the question set after any prompt change.
- **`routes/chats.py`**: `POST /api/chats/{id}/messages` checks the rate limit (`MESSAGES_PER_MINUTE`) and the daily budget. The rate limit lives in memory. So run **one API worker**. Then it saves the question **before** the answer (NFR-006) and streams SSE events `text` → `sources` → `done` (or `error`). `retry: true` answers the last saved question again without saving it twice. Every route goes through `own_chat()`/`own_customer()`: another user's chat is a 404 (NFR-012).
- **`retriever.py`**: pgvector `cosine_distance` on PostgreSQL. A Python cosine search on SQLite (tests only).
- **`ingest.py`** + **`chunking.py`** + **`embeddings.py`**: split with a character splitter. Then count the real tokens with the Gemini `countTokens` API and split again any chunk over `CHUNK_MAX_TOKENS`. Hash each chunk and embed only new hashes. `embeddings.py` calls `EMBEDDING_MODEL` (`gemini-embedding-001`) with `RETRIEVAL_DOCUMENT` for chunks and `RETRIEVAL_QUERY` for questions. It asks for `EMBEDDING_DIM` (1024) numbers and normalises them. The client is made lazily like the LLMs. Embedding happens **before** the DB transaction so an embedding error keeps the old chunks. The n8n RAG sync workflow (`../../n8n_workflows/rag_knowledge_base_sync`) writes to the same store with the same model. Change both together. `chunks` is unique on `(document_id, content_sha)`, which matches the build guide and the week 19 RAG sync SRS. Do not change the `chunks` or `documents` columns without checking that SRS.
- **`scraper.py`**: robots.txt first. One request at a time with `SCRAPER_DELAY_S` between them, measured from the end of the last response. Scope is `SCRAPER_START_PATH` plus `SCRAPER_EXTRA_PAGES`. trafilatura with `favor_precision=True` and nav/header/footer pruned: without it short pages fall back to the whole page with the menu. Known web documents are queued too so a 404 removes them. `start_run()` allows one run at a time (a "running" row older than 2 hours counts as crashed). The admin route starts it as an asyncio task. Tests inject `httpx.MockTransport` and a fake `sleep`. **Never run it against www.slt.lk without SLT's written approval (ISD-015).**
- **`security.py`**: bcrypt hashes. A JWT in the httpOnly cookie `slt_session` lasts `SESSION_IDLE_MINUTES` and is renewed on every request (FR-006). `current_user` reads the user row each time, so a disabled user is out at once (FR-004). Roles rank `sales_person < sales_manager < admin` via `require_role()`.
- **`usage.py`**: one `usage_costs` row per day in `TIMEZONE` (upsert). Prices per model prefix from config. `UsageMetadataCallbackHandler` in the chat route collects tokens.
- **`main.py`**: the uvicorn access log is off because it prints query strings (chat search words). The middleware logs only the method and the path and the status and the time. **Never log message text, passwords or reset tokens** (NFR-013). `EMAIL_PROVIDER=console` logs reset links, so it is for local runs only.
- Tables come from `Base.metadata.create_all` at start (plus `CREATE EXTENSION vector` and an HNSW index on PostgreSQL). **There is no Alembic yet**: add it before the first change to an existing table.

### Web (`web/src/`)

- Every page loads its data in the browser after login. `App.tsx` holds the routes. Pages are in `pages/`. `vite.config.ts` sends `/api` to `API_URL` (default `http://localhost:8000`) in `npm run dev`.
- `components/AppShell.tsx`: loads `/api/auth/me` and shows the menus of the role (FR-002). It logs out after 30 idle minutes. `useUser()` gives the user.
- `components/ChatView.tsx` serves `/chat` and `/chat/<id>` through one route `/chat/*` in `App.tsx`. A new chat is created on the first question and the URL changes with `navigate(..., { replace: true })`. One route keeps the view mounted. The chat id comes from `useLocation()` and the URL is not followed while an answer streams. Keep both, or the first answer of a new chat is lost.
- `components/Markdown.tsx`: answers render with react-markdown without raw HTML or images. Links work only for `ALLOWED_LINK_DOMAINS` (ISD-013). The web image gets it as `VITE_ALLOWED_LINK_DOMAINS` at build time. Tables sit in a scroll box (the week 14 fix for 360px screens).
- `lib/api.ts`: fetch wrapper and types. A 401 sends the user to `/login`. Error codes from the API (`{"detail": "<code>"}`) map to English text in `lib/text.ts`.
- Every screen must work at 360px with no side scroll (NFR-001). Colours are CSS variables in `src/globals.css` (deep blue and green). `Logo.tsx` shows the SLTMOBITEL Enterprise logo (`public/slt-logo.png`). `public/slt-mark.png` (its stripe mark) is the tab icon.
- The project requirement is React (not Next.js). Do not add server rendering or a Node server. Check the web app with `npm run lint` and `npm run build` (`tsc` then `vite build`).

## Code checks

- Pre-commit hooks run on every commit: file hygiene, gitleaks (secrets) and `ruff check` (`ruff.toml`) and ESLint for `web/`. Run them all with `uvx pre-commit run --all-files`. Do not skip them with `--no-verify`.
- Dependabot: `.github/dependabot.yml` for GitHub and `.gitlab/dependabot.yml` with `.gitlab/dependabot-ci.yml` for GitLab (dependabot-gitlab, weekly pipeline schedule with `DEPENDABOT=true`). Keep both config files in step.

## Deployment

Manual deployment (no CI/CD yet): clone the release tag on the VPS and run `docker compose up -d --build`. There are four containers. `db` is pgvector/pgvector:pg16. `api` and `web` (Nginx with the built React files) are built from this repo. `nginx` routes `/api` to the API with buffering off for the stream. Only `nginx` has a host port, on `127.0.0.1:${HTTP_PORT}`. The host Nginx with Certbot adds HTTPS and must also use `proxy_buffering off`. `docs/deployment_guide.md` is the step-by-step guide. Keep it in sync when ports, settings or steps change.

## Writing rules

Docs, UI text and replies use simple B2 English with short sentences. No em dashes. At most one comma per sentence.

## Git

This folder is its own repo (branch `main`). It will later go to GitHub as its own repository. Never commit or push without the user's permission. Ask each time. Commit straight to `main`. Never commit `.env`, real SLT price lists or database dumps.
