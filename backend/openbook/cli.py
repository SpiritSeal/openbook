"""Command line entry point for OpenBook."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.table import Table

from .config import AppConfig
from .ingest import compute_stats, ingest_documents, prefetch_model
from .search import SearchBackend
from .text import list_cached_papers, read_text_cache

app = typer.Typer(help="CLI utilities for the OpenBook lookup tool")
console = Console()

PapersDirOpt = Annotated[
    Optional[str], typer.Option("--papers-dir", help="Override papers directory", show_default=False)
]
DbOpt = Annotated[
    Optional[str], typer.Option("--db", help="Override Chroma persistence directory", show_default=False)
]
TextCacheOpt = Annotated[
    Optional[str], typer.Option("--text-cache", help="Override text cache directory", show_default=False)
]
CollectionOpt = Annotated[
    Optional[str], typer.Option("--collection", help="Override Chroma collection name", show_default=False)
]
ModelOpt = Annotated[
    Optional[str], typer.Option("--model", help="Override embedding model name", show_default=False)
]
TopKOpt = Annotated[
    Optional[int], typer.Option("--top-k", help="Override default top-k", show_default=False)
]


def resolve_config(
    *,
    papers_dir: Optional[Path] = None,
    db_path: Optional[Path] = None,
    text_cache: Optional[Path] = None,
    collection: Optional[str] = None,
    model: Optional[str] = None,
    top_k: Optional[int] = None,
) -> AppConfig:
    cfg = AppConfig.from_env()
    return cfg.with_overrides(
        papers_dir=papers_dir,
        chroma_path=db_path,
        text_cache_dir=text_cache,
        collection_name=collection,
        model_name=model,
        top_k_default=top_k,
    )


def _option_path(value: Optional[str]) -> Optional[Path]:
    return Path(value).resolve() if value else None


@app.command()
def config(
    papers_dir: PapersDirOpt = None,
    db: DbOpt = None,
    text_cache: TextCacheOpt = None,
    collection: CollectionOpt = None,
    model: ModelOpt = None,
    top_k: TopKOpt = None,
    show_paths: bool = typer.Option(False, "--paths", help="Include resolved filesystem paths"),
) -> None:
    """Print the resolved configuration."""

    cfg = resolve_config(
        papers_dir=_option_path(papers_dir),
        db_path=_option_path(db),
        text_cache=_option_path(text_cache),
        collection=collection,
        model=model,
        top_k=top_k,
    )
    data = asdict(cfg)
    if not show_paths:
        data["papers_dir"] = Path(data["papers_dir"]).name
        data["chroma_path"] = Path(data["chroma_path"]).name
        if data.get("text_cache_dir"):
            data["text_cache_dir"] = Path(data["text_cache_dir"]).name
    typer.echo(json.dumps(data, indent=2, default=str))


@app.command()
def prefetch_models(
    papers_dir: PapersDirOpt = None,
    db: DbOpt = None,
    text_cache: TextCacheOpt = None,
    collection: CollectionOpt = None,
    model: ModelOpt = None,
    top_k: TopKOpt = None,
) -> None:
    """Download the embedding model ahead of time."""

    cfg = resolve_config(
        papers_dir=_option_path(papers_dir),
        db_path=_option_path(db),
        text_cache=_option_path(text_cache),
        collection=collection,
        model=model,
        top_k=top_k,
    )
    console.print(f"Prefetching model '{cfg.model_name}'...")
    prefetch_model(cfg.model_name)
    console.print("Model is ready for offline use.")


@app.command()
def ingest(
    papers_dir: PapersDirOpt = None,
    db: DbOpt = None,
    text_cache: TextCacheOpt = None,
    collection: CollectionOpt = None,
    model: ModelOpt = None,
    top_k: TopKOpt = None,
    chunk_target: int = typer.Option(230, help="Target tokens per chunk"),
    overlap: int = typer.Option(50, help="Approximate token overlap"),
) -> None:
    """Parse HTML, chunk, embed, and index the papers."""

    cfg = resolve_config(
        papers_dir=_option_path(papers_dir),
        db_path=_option_path(db),
        text_cache=_option_path(text_cache),
        collection=collection,
        model=model,
        top_k=top_k,
    )
    if not cfg.papers_dir.exists():
        raise typer.BadParameter(f"Papers directory not found: {cfg.papers_dir}")
    stats = ingest_documents(
        cfg,
        chunk_target=chunk_target,
        overlap=overlap,
    )
    table = Table(title="Ingestion summary")
    table.add_column("Metric")
    table.add_column("Value", justify="right")
    for key, value in stats.items():
        table.add_row(key, str(value))
    console.print(table)


@app.command()
def stats(
    papers_dir: PapersDirOpt = None,
    db: DbOpt = None,
    text_cache: TextCacheOpt = None,
    collection: CollectionOpt = None,
    model: ModelOpt = None,
    top_k: TopKOpt = None,
) -> None:
    """Show current index statistics."""

    cfg = resolve_config(
        papers_dir=_option_path(papers_dir),
        db_path=_option_path(db),
        text_cache=_option_path(text_cache),
        collection=collection,
        model=model,
        top_k=top_k,
    )
    metrics = compute_stats(cfg)
    table = Table(title="Index stats")
    table.add_column("Metric")
    table.add_column("Value", justify="right")
    for key, value in metrics.items():
        table.add_row(key, str(value))
    console.print(table)


@app.command()
def clear(
    papers_dir: PapersDirOpt = None,
    db: DbOpt = None,
    text_cache: TextCacheOpt = None,
    collection: CollectionOpt = None,
    model: ModelOpt = None,
    top_k: TopKOpt = None,
    force: bool = typer.Option(False, "--force", help="Skip confirmation prompt"),
) -> None:
    """Delete the entire Chroma collection."""

    cfg = resolve_config(
        papers_dir=_option_path(papers_dir),
        db_path=_option_path(db),
        text_cache=_option_path(text_cache),
        collection=collection,
        model=model,
        top_k=top_k,
    )
    if not force:
        confirm = typer.confirm(
            f"Delete collection '{cfg.collection_name}' stored at {cfg.chroma_path}?",
            default=False,
        )
        if not confirm:
            typer.echo("Aborted.")
            raise typer.Exit(code=0)
    backend = SearchBackend.from_config(cfg)
    backend.delete_all()
    console.print("Collection deleted.")


@app.command()
def query(
    query_text: Annotated[str, typer.Argument(help="Search query")],
    papers_dir: PapersDirOpt = None,
    db: DbOpt = None,
    text_cache: TextCacheOpt = None,
    collection: CollectionOpt = None,
    model: ModelOpt = None,
    top_k: TopKOpt = None,
    limit: Annotated[Optional[int], typer.Option("-k", "--top", help="Override number of results")] = None,
    show_context: bool = typer.Option(False, help="Show full paragraph context"),
) -> None:
    """Query the vector index from the CLI."""

    cfg = resolve_config(
        papers_dir=_option_path(papers_dir),
        db_path=_option_path(db),
        text_cache=_option_path(text_cache),
        collection=collection,
        model=model,
        top_k=top_k,
    )
    backend = SearchBackend.from_config(cfg)
    hits = backend.query_hits(query_text, top_k=limit)
    if not hits:
        console.print("No results found.")
        raise typer.Exit(code=0)
    for idx, hit in enumerate(hits, start=1):
        console.print(f"{idx}. {hit.paper_title} (paper {hit.paper_id}) score={hit.score:.3f}")
        console.print(f"Paragraphs {hit.range.start}-{hit.range.end}")
        console.print(hit.excerpt)
        console.print("")
        if show_context and cfg.text_cache_dir:
            cache = read_text_cache(cfg.text_cache_dir, hit.paper_id)
            paragraphs = cache.get("paragraphs", []) if isinstance(cache, dict) else []
            if isinstance(paragraphs, list):
                start_idx = max(hit.range.start - 1, 0)
                end_idx = min(hit.range.end + 2, len(paragraphs) - 1)
                for i in range(start_idx, end_idx + 1):
                    marker = ">>" if hit.range.start <= i <= hit.range.end else "  "
                    console.print(f"{marker} [{i}] {paragraphs[i]}")
                console.print("")


@app.command()
def doctor(
    papers_dir: PapersDirOpt = None,
    db: DbOpt = None,
    text_cache: TextCacheOpt = None,
    collection: CollectionOpt = None,
    model: ModelOpt = None,
    top_k: TopKOpt = None,
) -> None:
    """Run readiness checks before the exam."""

    cfg = resolve_config(
        papers_dir=_option_path(papers_dir),
        db_path=_option_path(db),
        text_cache=_option_path(text_cache),
        collection=collection,
        model=model,
        top_k=top_k,
    )
    checks: list[tuple[str, bool, str]] = []
    checks.append(("Papers directory exists", cfg.papers_dir.exists(), str(cfg.papers_dir)))
    html_files = list(cfg.papers_dir.glob("*.html")) if cfg.papers_dir.exists() else []
    checks.append(("HTML corpus present", len(html_files) > 0, f"{len(html_files)} files"))
    backend = SearchBackend.from_config(cfg)
    chunk_count = backend.count()
    checks.append(("Vector index populated", chunk_count > 0, f"{chunk_count} chunks"))
    if cfg.text_cache_dir:
        cached = list_cached_papers(cfg.text_cache_dir)
        checks.append(("Text cache available", len(cached) > 0, f"{len(cached)} papers"))
    table = Table(title="Doctor report")
    table.add_column("Check")
    table.add_column("Status")
    table.add_column("Details")
    for name, ok, detail in checks:
        status = "OK" if ok else "FAIL"
        table.add_row(name, status, detail)
    console.print(table)
    if not all(flag for _, flag, _ in checks):
        raise typer.Exit(code=1)


def run() -> None:
    """Entry point used for console_scripts."""

    app()


if __name__ == "__main__":  # pragma: no cover
    run()

