"""Configuration helpers for the OpenBook application."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Optional


@dataclass(slots=True)
class AppConfig:
    """Runtime configuration resolved from environment or defaults."""

    papers_dir: Path
    chroma_path: Path
    collection_name: str = "openbook-v1"
    text_cache_dir: Optional[Path] = None
    model_name: str = "all-MiniLM-L6-v2"
    top_k_default: int = 5

    @staticmethod
    def from_env() -> "AppConfig":
        import os

        base = Path.cwd()
        if "backend" in base.parts[-2:]:
            base = base.parent
        papers_dir = Path(os.getenv("OPENBOOK_PAPERS_DIR", base / "papers-html")).resolve()
        chroma_path = Path(os.getenv("OPENBOOK_DB", base / "data" / "chroma")).resolve()
        text_cache = Path(os.getenv("OPENBOOK_TEXT_CACHE", base / "data" / "text-cache")).resolve()
        collection = os.getenv("OPENBOOK_COLLECTION", "openbook-v1")
        model = os.getenv("OPENBOOK_MODEL", "all-MiniLM-L6-v2")
        top_k = int(os.getenv("OPENBOOK_TOP_K", "5"))
        return AppConfig(
            papers_dir=papers_dir,
            chroma_path=chroma_path,
            text_cache_dir=text_cache,
            collection_name=collection,
            model_name=model,
            top_k_default=top_k,
        )

    def with_overrides(
        self,
        *,
        papers_dir: Path | None = None,
        chroma_path: Path | None = None,
        text_cache_dir: Path | None = None,
        collection_name: str | None = None,
        model_name: str | None = None,
        top_k_default: int | None = None,
    ) -> "AppConfig":
        return replace(
            self,
            papers_dir=papers_dir or self.papers_dir,
            chroma_path=chroma_path or self.chroma_path,
            text_cache_dir=text_cache_dir or self.text_cache_dir,
            collection_name=collection_name or self.collection_name,
            model_name=model_name or self.model_name,
            top_k_default=top_k_default or self.top_k_default,
        )
