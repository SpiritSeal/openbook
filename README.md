# Tool for Open-Book Exam Resource Lookup

Fully local lookup system over the HTML corpus in [`./papers-html/`](./papers-html/). The tool supports three workflows:

1. **CLI ingestion and validation**: parse, chunk, embed (all-MiniLM-L6-v2 via ChromaDB), and run quick searches.
2. **FastAPI backend**: read-only semantic search and text-serving endpoints.
3. **SvelteKit + Tailwind UI**: exam-day interface with top results and scrollable context.

Everything runs locally; Docker Compose wiring is provided for a single command launch.

## Requirements

- Python 3.11+ (CLI + API)
- Node 20+ (frontend dev) and npm
- Docker (optional, for containerized run)

Python dependencies are declared in `pyproject.toml`; the frontend has its own `package.json`.

## Project Layout

- `backend/openbook/` – CLI, ingestion pipeline, FastAPI app.
- `frontend/` – SvelteKit web client with Tailwind styling.
- `data/` – Chroma persistence (`data/chroma/`) and normalized text cache (`data/text-cache/`).
- `.cache/hf/` – local Hugging Face cache for embedding models.
- `docker-compose.yml` – brings up backend (`api`) and frontend (`web`) together.

## CLI Usage

Install the backend package (editable install recommended during development):

```bash
pip install -e .
```

Available commands:

| Command | Purpose |
| --- | --- |
| `openbook-cli config [--paths]` | Print resolved configuration (paths default to project-relative names). |
| `openbook-cli prefetch-models` | Download `all-MiniLM-L6-v2` into `~/.cache/hf` (or the configured cache dir). |
| `openbook-cli ingest [--chunk-target 230 --overlap 50]` | Parse HTML, chunk, embed, and upsert into Chroma. Generates text cache JSON alongside. |
| `openbook-cli stats` | Show counts for papers, chunks, and text-cache files. |
| `openbook-cli query "question" [-k 5 --show-context]` | Run a semantic search from the terminal and optionally print highlighted context. |
| `openbook-cli doctor` | Exam-day readiness check: verifies corpus, index, and caches. |
| `openbook-cli clear` | Drop the current Chroma collection (prompted unless `--force`). |

CLI options let you override `--papers-dir`, `--db`, `--text-cache`, `--collection`, `--model`, and `--top-k` when needed.

## Running the Backend Locally

After installing dependencies and ingesting the corpus:

```bash
uvicorn openbook.api:app --reload --host 0.0.0.0 --port 8000
```

Environment variables (defaults shown) control runtime paths:

```bash
export OPENBOOK_PAPERS_DIR="$(pwd)/papers-html"
export OPENBOOK_DB="$(pwd)/data/chroma"
export OPENBOOK_TEXT_CACHE="$(pwd)/data/text-cache"
export OPENBOOK_COLLECTION="openbook-v1"
export OPENBOOK_MODEL="all-MiniLM-L6-v2"
```

Key endpoints:

- `GET /health`
- `POST /api/v1/search` → `{ q: string, k?: number }`
- `GET /api/v1/papers`
- `GET /api/v1/papers/{paper_id}/text`

## Frontend (SvelteKit + Tailwind)

```bash
cd frontend
npm install
npm run dev -- --host --port 3000
```

Set `PUBLIC_API_URL` (defaults to `http://localhost:8000`) to point at the FastAPI backend. The UI supports keyboard navigation, displays top-5 results, and streams highlighted context for the selected chunk.

## Docker Compose

End-to-end run (requires prior ingestion so the database exists):

```bash
docker compose up --build
```

Shared bind mounts keep everything local:

- `./papers-html` mounted read-only into the API container
- `./data/chroma` and `./data/text-cache` for persisted embeddings + paragraphs
- `./.cache/hf` for the embedding model cache

The web client is published on `http://localhost:3000`, backend on `http://localhost:8000`.

## Exam Readiness Checklist

1. `openbook-cli prefetch-models`
2. `openbook-cli ingest`
3. `openbook-cli doctor`
4. Launch services (`uvicorn` + `npm run dev`, or `docker compose up`)
5. Optionally run a few `openbook-cli query` smoke tests.

All heavy lifting (parsing, embedding) happens ahead of time so the exam workflow stays offline and responsive.
