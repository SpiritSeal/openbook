# Open‑Book Lookup Tool — Implementation Plan

## Scope Summary
- Build a local, embedding‑based lookup tool over `./papers-html/`.
- Backend: FastAPI + ChromaDB using `all-MiniLM-L6-v2`.
- Frontend: SvelteKit + Tailwind for search + scrollable context.
- CLI handles all preprocessing (parse, chunk, embed, index) and also exposes a headless query command for quick testing.
- Ship a Docker Compose that runs the backend and frontend locally, fully offline, with shared volumes.

## Milestones and Acceptance Criteria

### M1 — Project Scaffolding (0.5 day)
- Tasks
  - Create `backend/openbook` Python package with `api.py`, `ingest.py`, `search.py`, `text.py`, `cli.py`.
  - Typer‑based CLI entry point: `openbook-cli` (via `pyproject.toml` script entry).
  - Add `requirements.txt` (FastAPI, uvicorn, chromadb, sentence-transformers, beautifulsoup4, lxml, typer, pydantic, python-dotenv).
- Acceptance
  - `python -m openbook.cli --help` prints usage.

### M2 — Ingestion Pipeline (1 day)
- Tasks
  - HTML → text extractor (BeautifulSoup + fallback heuristics).
  - Paragraph list builder (drop nav/boilerplate, keep headings/lists).
  - Chunker with sliding window: target ~230 tokens, 50‑token overlap.
  - Embedding function: `all-MiniLM-L6-v2` (SentenceTransformers via Chroma).
  - Persist chunks into Chroma collection `openbook-v1` in `./data/chroma`.
  - Emit normalized paragraph JSON to `./data/text-cache/{paper_id}.json`.
- CLI
  - `openbook-cli prefetch-models`
  - `openbook-cli ingest --papers-dir ./papers-html --db ./data/chroma --collection openbook-v1 --chunk-target 230 --overlap 50`
  - `openbook-cli stats` and `openbook-cli clear`.
- Acceptance
  - Running `ingest` indexes all HTML files and reports counts (papers, paragraphs, chunks).
  - Re‑running is idempotent (either upsert or requires explicit `clear`).

### M3 — Search API (0.5 day)
- Tasks
  - FastAPI app with `/health`, `POST /api/v1/search`, `GET /api/v1/papers`, `GET /api/v1/papers/{paper_id}/text`.
  - Config via env: `OPENBOOK_DB=./data/chroma`, `OPENBOOK_COLLECTION=openbook-v1`, `OPENBOOK_PAPERS_DIR=./papers-html`.
  - Query path: embed → Chroma `query` → map results to paragraph ranges and paper metadata.
- Acceptance
  - `curl :8000/health` returns ok.
  - `POST /api/v1/search` returns 5 results for a sample query with expected paper ids.
  - `GET /api/v1/papers/{id}/text` returns paragraph list.

### M4 — Frontend UI (1 day)
- Tasks
  - SvelteKit app with Tailwind; env `VITE_API_URL`.
  - Search page: input + results list (title, score, excerpt, “Open context”).
  - Context panel: fetch text, scroll to and highlight the matched paragraph range; keyboard navigation (↑/↓ to move between results).
- Acceptance
  - Manual test: type a query; see top‑5; open a result; context panel scrolls and highlights matches.

### M5 — Docker Compose (0.5 day)
- Tasks
  - Backend image: python:3.11‑slim; install deps; `CMD uvicorn openbook.api:app --host 0.0.0.0 --port 8000`.
  - Frontend image: node LTS; build SvelteKit; serve on `3000`.
  - Volumes: bind mount `./papers-html`, `./data/chroma`, `./.cache/hf`.
  - Makefile or `npm run` scripts for common flows.
- Acceptance
  - `docker compose up` brings up `web` on `localhost:3000` and `api` on `localhost:8000`.

### M6 — Exam Mode Hardening (0.5 day)
- Tasks
  - Lock API to read‑only (no ingestion endpoints exposed).
  - Tight CORS to the web container origin only.
  - Command to verify offline readiness: `openbook-cli doctor` checks model cache, DB path, collection, paper count.
- Acceptance
  - `doctor` reports green; stop the network adapter and confirm queries still work.

### M7 — Polish and Extras (optional, 0.5–1 day)
- Add a simple reranker (optional, offline‑only cross‑encoder if pre‑downloaded) with a feature flag.
- Add `openbook-cli export --format csv/json` for result auditing.
- Result deduplication (by paragraph range + hash) when multiple chunks overlap.

## Detailed Task Breakdown

### CLI
- Options
  - `--papers-dir` (default `./papers-html`)
  - `--db` (default `./data/chroma`)
  - `--collection` (default `openbook-v1`)
  - `--chunk-target` (default `230`)
  - `--overlap` (default `50`)
  - `--workers` (optional parallelism)
- Behaviors
  - Deterministic paper id from filename prefix (e.g., `15-…html` → `paper_id=15`).
  - Skip unchanged files using a content hash cache (optional v2).

### Backend
- Env vars
  - `OPENBOOK_DB=./data/chroma`
  - `OPENBOOK_COLLECTION=openbook-v1`
  - `OPENBOOK_PAPERS_DIR=./papers-html`
  - `OPENBOOK_TEXT_CACHE=./data/text-cache`
- Data access
  - Reuse the same embedding function as indexing to embed queries.
  - Map Chroma metadata back to paper ids and paragraph ranges.

### Frontend
- States: `query`, `results[]`, `activeIndex`, `context { paper_id, paragraphs, highlightRange }`.
- Keyboard: Up/Down to change active result; Enter focuses context panel.
- Layout: Two columns (results | context), responsive fallback to stacked layout.

## Risks and Mitigations
- Model not cached → run `prefetch-models`; mount `HF_HOME` cache volume.
- Token length mismatch → keep chunks ≤ 250 tokens; test search quality.
- Some HTML pages are noisy → robust paragraph extraction, keep headings, strip nav.

## Verification Checklist
- [ ] `openbook-cli prefetch-models` works offline after first run.
- [ ] `openbook-cli ingest` indexes all files in `papers-html`.
- [ ] `POST /api/v1/search` returns 5 consistent results for sample queries.
- [ ] Frontend can open and scroll context with highlight.
- [ ] `docker compose up` serves `web` and `api`; volumes persist.
- [ ] `openbook-cli doctor` reports OK before the exam.

## Rough Timeline (2.5–4 days total)
- Day 1: M1 + most of M2.
- Day 2: Finish M2, M3.
- Day 3: M4 + M5.
- Buffer: M6 + M7 polish.

