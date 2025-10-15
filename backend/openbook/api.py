"""FastAPI application for the OpenBook search service."""

from __future__ import annotations

import os

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .config import AppConfig
from .models import PaperMetadata, PaperText, SearchRequest, SearchResponse
from .search import SearchBackend
from .text import iter_cached_payloads, read_text_cache


def create_app() -> FastAPI:
    config = AppConfig.from_env()
    app = FastAPI(title="OpenBook Lookup API", version="1.0.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    allowed_origin = os.getenv("OPENBOOK_FRONTEND_ORIGIN")
    if allowed_origin:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[allowed_origin],
            allow_methods=["GET", "POST"],
            allow_headers=["*"],
        )

    app.state.config = config
    app.state.backend = SearchBackend.from_config(config)

    def get_config() -> AppConfig:
        return app.state.config  # type: ignore[return-value]

    def get_backend() -> SearchBackend:
        return app.state.backend  # type: ignore[return-value]

    @app.get("/")
    async def root() -> dict[str, str]:
        return {"message": "Welcome to OpenBook!"}

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/v1/search", response_model=SearchResponse)
    async def search(
        payload: SearchRequest,
        backend: SearchBackend = Depends(get_backend),
        cfg: AppConfig = Depends(get_config),
    ) -> SearchResponse:
        top_k = payload.k or cfg.top_k_default
        hits = backend.query_hits(payload.q, top_k=top_k)
        return SearchResponse(query=payload.q, results=hits)

    @app.get("/api/v1/papers", response_model=list[PaperMetadata])
    async def list_papers(
        backend: SearchBackend = Depends(get_backend),
        cfg: AppConfig = Depends(get_config),
    ) -> list[PaperMetadata]:
        items: list[PaperMetadata] = []
        seen: set[str] = set()
        text_cache_dir = cfg.text_cache_dir
        if text_cache_dir:
            for payload in iter_cached_payloads(text_cache_dir):
                paper_id = str(payload.get("paper_id")) if payload.get("paper_id") else None
                if not paper_id or paper_id in seen:
                    continue
                title = str(payload.get("paper_title", "Untitled"))
                source = str(payload.get("source_path", ""))
                items.append(
                    PaperMetadata(
                        paper_id=paper_id,
                        paper_title=title,
                        source_path=source,
                    )
                )
                seen.add(paper_id)
        if not items:
            dump = backend.collection.get(include=["metadatas"], limit=None)
            for meta_list in dump.get("metadatas", []):
                if not isinstance(meta_list, list):
                    continue
                for meta in meta_list:
                    if not isinstance(meta, dict):
                        continue
                    paper_id = str(meta.get("paper_id")) if meta.get("paper_id") else None
                    if not paper_id or paper_id in seen:
                        continue
                    title = str(meta.get("paper_title", "Untitled"))
                    source = str(meta.get("source_path", ""))
                    items.append(
                        PaperMetadata(
                            paper_id=paper_id,
                            paper_title=title,
                            source_path=source,
                        )
                    )
                    seen.add(paper_id)
        items.sort(key=lambda item: item.paper_id)
        return items

    @app.get("/api/v1/papers/{paper_id}/text", response_model=PaperText)
    async def paper_text(
        paper_id: str,
        cfg: AppConfig = Depends(get_config),
    ) -> PaperText:
        if not cfg.text_cache_dir:
            raise HTTPException(status_code=404, detail="Text cache not enabled")
        try:
            payload = read_text_cache(cfg.text_cache_dir, paper_id)
        except FileNotFoundError as exc:  # pragma: no cover - fast path
            raise HTTPException(status_code=404, detail="Paper not found") from exc
        paragraphs = payload.get("paragraphs", [])
        if not isinstance(paragraphs, list):
            paragraphs = []
        return PaperText(
            paper_id=str(payload.get("paper_id", paper_id)),
            paper_title=str(payload.get("paper_title", "Untitled")),
            paragraphs=[str(p) for p in paragraphs],
        )

    return app


app = create_app()
