"""Document ingestion utilities."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Sequence

from bs4 import BeautifulSoup
from rich.progress import Progress

from .config import AppConfig
from .search import SearchBackend
from .text import write_text_cache


@dataclass(slots=True)
class RawDocument:
    paper_id: str
    title: str
    source_path: Path
    paragraphs: Sequence[str]


@dataclass(slots=True)
class ChunkRecord:
    chunk_id: str
    paper_id: str
    paper_title: str
    source_path: str
    chunk_index: int
    paragraph_start: int
    paragraph_end: int
    text: str


def load_html_file(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def extract_paragraphs(html: str) -> tuple[str, list[str]]:
    soup = BeautifulSoup(html, "lxml")
    title = soup.title.string.strip() if soup.title and soup.title.string else "Untitled"
    for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
        tag.decompose()
    paragraphs: list[str] = []
    for block in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li"]):
        text = " ".join(block.stripped_strings)
        if not text:
            continue
        if len(text) < 3 and block.name not in {"h1", "h2", "h3"}:
            continue
        paragraphs.append(text)
    return title, paragraphs


def iter_documents(papers_dir: Path) -> Iterator[RawDocument]:
    for path in sorted(papers_dir.glob("*.html")):
        html = load_html_file(path)
        title, paragraphs = extract_paragraphs(html)
        paper_id = path.stem.split("-", 1)[0]
        yield RawDocument(paper_id=paper_id, title=title, source_path=path, paragraphs=paragraphs)


def chunk_paragraphs(
    paragraphs: Sequence[str],
    target_tokens: int = 230,
    overlap_tokens: int = 50,
) -> list[tuple[int, int, str]]:
    if not paragraphs:
        return []
    chunks: list[tuple[int, int, str]] = []
    start = 0
    while start < len(paragraphs):
        end = start
        token_count = 0
        span: list[str] = []
        while end < len(paragraphs) and token_count < target_tokens:
            text = paragraphs[end]
            span.append(text)
            token_count += len(text.split())
            end += 1
        if not span:
            break
        chunks.append((start, end - 1, "\n".join(span)))
        if end >= len(paragraphs):
            break
        if overlap_tokens <= 0:
            start = end
            continue
        overlap_tokens_consumed = 0
        new_start = end
        while new_start > start and overlap_tokens_consumed < overlap_tokens:
            new_start -= 1
            overlap_tokens_consumed += len(paragraphs[new_start].split())
        start = max(new_start, start + 1)
    return chunks


def build_chunks(doc: RawDocument, target_tokens: int, overlap_tokens: int) -> list[ChunkRecord]:
    chunk_records: list[ChunkRecord] = []
    chunks = chunk_paragraphs(doc.paragraphs, target_tokens, overlap_tokens)
    for idx, (start, end, text) in enumerate(chunks):
        chunk_records.append(
            ChunkRecord(
                chunk_id=f"{doc.paper_id}:{idx:04d}",
                paper_id=doc.paper_id,
                paper_title=doc.title,
                source_path=str(doc.source_path),
                chunk_index=idx,
                paragraph_start=start,
                paragraph_end=end,
                text=text,
            )
        )
    return chunk_records


def ingest_documents(
    config: AppConfig,
    *,
    chunk_target: int = 230,
    overlap: int = 50,
    show_progress: bool = True,
) -> dict[str, int]:
    backend = SearchBackend.from_config(config)
    stats = {"papers": 0, "paragraphs": 0, "chunks": 0}
    progress: Progress | None = None
    task_id = None
    documents = list(iter_documents(config.papers_dir))
    if show_progress:
        progress = Progress(transient=True)
        progress.start()
        task_id = progress.add_task("Indexing papers", total=len(documents))
    try:
        for doc in documents:
            stats["papers"] += 1
            stats["paragraphs"] += len(doc.paragraphs)
            chunk_records = build_chunks(doc, chunk_target, overlap)
            stats["chunks"] += len(chunk_records)
            if config.text_cache_dir:
                write_text_cache(
                    config.text_cache_dir,
                    {
                        "paper_id": doc.paper_id,
                        "paper_title": doc.title,
                        "source_path": str(doc.source_path),
                        "paragraphs": list(doc.paragraphs),
                    },
                )
            if chunk_records:
                backend.collection.upsert(
                    ids=[c.chunk_id for c in chunk_records],
                    documents=[c.text for c in chunk_records],
                    metadatas=[
                        {
                            "paper_id": c.paper_id,
                            "paper_title": c.paper_title,
                            "source_path": c.source_path,
                            "chunk_index": c.chunk_index,
                            "paragraph_start": c.paragraph_start,
                            "paragraph_end": c.paragraph_end,
                        }
                        for c in chunk_records
                    ],
                )
            if progress and task_id is not None:
                progress.advance(task_id, 1)
    finally:
        if progress:
            progress.stop()
    return stats


def compute_stats(config: AppConfig) -> dict[str, int]:
    backend = SearchBackend.from_config(config)
    chunk_count = backend.count()
    collection_dump = backend.collection.get(include=["metadatas"], limit=None)
    metadatas = collection_dump.get("metadatas", [])
    paper_ids = {
        meta.get("paper_id")
        for meta_list in metadatas
        for meta in (meta_list if isinstance(meta_list, list) else [meta_list])
        if isinstance(meta, dict)
    }
    paragraph_cache = 0
    if config.text_cache_dir and config.text_cache_dir.exists():
        paragraph_cache = sum(1 for _ in config.text_cache_dir.glob("*.json"))
    return {
        "chunks": chunk_count,
        "papers_indexed": len({p for p in paper_ids if p}),
        "text_cache_files": paragraph_cache,
    }


def prefetch_model(model_name: str) -> None:
    from sentence_transformers import SentenceTransformer

    SentenceTransformer(model_name)
