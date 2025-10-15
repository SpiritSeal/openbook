# Open‑Book Lookup Tool — Architecture

## 1) Goal
- Provide a fully local, reliable, fast lookup tool for an open‑book exam.
- Input corpus: HTML files in `./papers-html/` (already generated via PowerShell scripts in `dataset-generation/`).
- Query time: Return the top 5 semantically relevant excerpts with a scrollable context view.
- Keep all heavy processing (parsing, chunking, embedding, indexing) in a CLI done before the exam; the GUI is for query + reading context only.

## 2) Requirements and Constraints
- Local only: no dependence on external services during the exam.
- Backend: FastAPI + ChromaDB (embedding model: `all-MiniLM-L6-v2`).
- Frontend: SvelteKit + Tailwind CSS.
- Docker Compose: one service for the backend API, one for the web app; both share volumes for the papers, vector DB, and model cache.
- Show top‑5 results per query; enable scrolling through surrounding context.
- Source of truth for content: the HTML files in `./papers-html/`.

## 3) High‑Level Design
- CLI (Python) performs one‑time or periodic indexing: parse HTML → extract text → chunk → embed → persist in ChromaDB with rich metadata.
- Backend (FastAPI) is read‑only during the exam: accepts queries, runs vector search, returns results + metadata to fetch the right context.
- Frontend (SvelteKit) provides a search UI, renders excerpts, and offers a scrollable context panel sourced from backend text endpoints.

## 4) Components

### 4.1 CLI (Python package `openbook`)
- Commands (examples):
  - `openbook-cli prefetch-models` — pre‑download `all-MiniLM-L6-v2` into a local cache.
  - `openbook-cli ingest --papers-dir ./papers-html --db ./data/chroma` — parse, chunk, embed, and index documents.
  - `openbook-cli query --q "…" --k 5` — run the same search pipeline headless for quick tests.
  - `openbook-cli stats` — counts, duplicate checks, orphaned chunks, etc.
  - `openbook-cli clear` — drop the Chroma collection.

- Responsibilities:
  - HTML parsing and cleanup (BeautifulSoup) to extract readable text blocks (paragraphs/headers/lists) and lightweight metadata (titles, sections).
  - Deterministic chunking: paragraph‑aware sliding windows to ~220–250 tokens with 40–60 overlap (tuned for all‑MiniLM max sequence ≈ 256 tokens).
  - Embedding via Chroma’s `SentenceTransformerEmbeddingFunction('all-MiniLM-L6-v2')` running locally.
  - Persist to a single Chroma collection.

### 4.2 Backend (FastAPI)
- Read‑only search + content endpoints, backed by the same Chroma persistence directory used by the CLI.
- Endpoints (stable v1):
  - `GET /health` → `{ status: "ok" }`.
  - `GET /api/v1/papers` → list indexed papers: id, title, path.
  - `GET /api/v1/papers/{paper_id}/text` → normalized full text (array of paragraphs with indices) for the UI context panel.
  - `POST /api/v1/search` with body `{ q: string, k?: number=5 }` → returns top‑k results with excerpt, paper id, paragraph index ranges, and scores.

- Search pipeline in API:
  1) Embed the query with the same model.
  2) Vector similarity search (cosine) in Chroma.
  3) Return for each hit:
     - `paper_id`, `paper_title`.
     - `chunk_index`, `paragraph_start`, `paragraph_end`.
     - `excerpt` (the chunk string), `score`.
     - `source_path` (relative path inside `papers-html/`).

### 4.3 Frontend (SvelteKit + Tailwind)
- Pages:
  - `/` — search page with input, top‑5 result list, keyboard nav.
  - Right‑side context panel: when a result is selected, fetches `/api/v1/papers/{paper_id}/text`, highlights the related paragraph range, and scrolls to it.

- UX notes:
  - Query box with submit on Enter.
  - Results show title, score, excerpt, and a “Open context” action.
  - Context panel is a scrollable column with soft‑highlight of the matching paragraphs, plus the immediate neighbors for extra context.

## 5) Data Model

### 5.1 Chroma Collection
- Collection name (default): `openbook-v1`.
- Persist dir: `./data/chroma`.
- For each chunk/document:
  - `id`: globally unique chunk id (e.g., `${paper_id}:${chunk_index}`).
  - `document`: the chunk text.
  - `embeddings`: vector from `all-MiniLM-L6-v2`.
  - `metadata` (key fields):
    - `paper_id`: two‑digit string matching the filename prefix in `papers-html/`.
    - `paper_title`: normalized title pulled from HTML `<title>`.
    - `source_path`: relative HTML file path in `papers-html/`.
    - `chunk_index`: integer.
    - `paragraph_start` / `paragraph_end`: inclusive indices in the normalized paragraph list.
    - `char_start` / `char_end` (optional): offsets into a normalized full‑text string (best‑effort).

### 5.2 Normalized Text Cache (for context endpoint)
- For each paper, the CLI stores a JSON alongside the index under `./data/text-cache/{paper_id}.json`:
  - `{ paper_id, paper_title, paragraphs: string[] }`.
- The backend serves these via `/api/v1/papers/{paper_id}/text` to power the scrollable view.

## 6) Content Extraction and Chunking
- HTML → text: use BeautifulSoup to drop scripts/styles/nav, keep headings, paragraphs, list items.
- Paragraph list construction:
  - Split on block tags; trim whitespace; collapse consecutive blank lines.
  - Discard very short boilerplate lines (e.g., < 3 characters) except headings.
- Chunker:
  - Sliding window over paragraph indices to target ~230 tokens per chunk (approximate token count by whitespace or an optional lightweight token counter).
  - 50‑token overlap to preserve continuity.
  - Record the paragraph index span for each chunk.

## 7) Offline and Caching
- Embedding model: `all-MiniLM-L6-v2` downloaded ahead of time.
- Cache locations mounted as volumes so both CLI and API reuse the same local model cache:
  - `HF_HOME` or `HF_HUB_CACHE` (e.g., `/cache/hf`).
  - Chroma persistence at `./data/chroma`.
- No network calls in the exam path; only local file and DB access.

## 8) Docker Compose (concept)
- Services:
  - `api`: FastAPI app running Uvicorn, mounts `papers-html`, `data/chroma`, and model cache; exposes `:8000`.
  - `web`: SvelteKit app served by Node, configured to talk to `API_URL=http://api:8000`, exposes `:3000`.
- Named volumes or bind mounts:
  - `./papers-html:/app/papers-html:ro`
  - `./data/chroma:/app/data/chroma`
  - `./.cache/hf:/app/.cache/hf`

## 9) Directory Layout (proposed)
- `backend/`
  - `openbook/`
    - `__init__.py`
    - `cli.py` (Typer‑based CLI)
    - `ingest.py` (parse/chunk/embed/store)
    - `search.py` (Chroma client helpers)
    - `text.py` (normalized text cache build/serve)
    - `api.py` (FastAPI app factory + routers)
- `frontend/` (SvelteKit project)
- `data/chroma/` (persisted vector DB)
- `data/text-cache/` (normalized paragraph JSON files)
- `papers-html/` (corpus)
- `docker-compose.yml`

## 10) API Contracts (examples)
- `POST /api/v1/search`
  - Request: `{ "q": "What is InferLine?", "k": 5 }`
  - Response: `{
      "query": "…",
      "results": [
        {
          "paper_id": "15",
          "paper_title": "InferLine: ML Prediction Pipeline…",
          "source_path": "papers-html/15-1812-01776-inferline-ml-prediction-pipeline-provisioning-and-management-for-tight-latency.html",
          "chunk_index": 12,
          "paragraph_start": 30,
          "paragraph_end": 32,
          "excerpt": "…",
          "score": 0.83
        },
        …
      ]
    }`

- `GET /api/v1/papers/{paper_id}/text`
  - Response: `{ "paper_id": "15", "paper_title": "…", "paragraphs": ["…", "…", …] }`

## 11) Observability and Validation
- CLI prints ingestion stats: number of papers, paragraphs, chunks, and total embedding time.
- API logs query latency and number of hits.
- Optional local HTML preview of a paper with highlighted paragraph span for manual spot checks (developer utility route, disabled in production).

## 12) Performance Notes
- all‑MiniLM‑L6‑v2 is fast on CPU; pre‑build embeddings out of band.
- Keep chunks short for accuracy and fast similarity lookups; measure retrieval quality with a small set of known Q→paper expectations.

## 13) Security and Privacy
- Everything runs locally; no telemetry; static files served read‑only.
- CORS restricted to the local frontend origin in exam mode.

## 14) Extensibility
- Pluggable embedders (e.g., switch to a local `gte-small` or add cross‑encoder reranker later).
- Support additional corpora directories.
- Export/import the Chroma collection for backups.

