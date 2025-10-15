"""Utilities for normalized paragraph caches."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Iterator, Mapping


def cache_path(text_cache_dir: Path, paper_id: str) -> Path:
    return text_cache_dir / f"{paper_id}.json"


def write_text_cache(text_cache_dir: Path, payload: Mapping[str, object]) -> None:
    text_cache_dir.mkdir(parents=True, exist_ok=True)
    paper_id = str(payload["paper_id"])
    path = cache_path(text_cache_dir, paper_id)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def read_text_cache(text_cache_dir: Path, paper_id: str) -> dict[str, object]:
    path = cache_path(text_cache_dir, paper_id)
    data = json.loads(path.read_text(encoding="utf-8"))
    return data


def list_cached_papers(text_cache_dir: Path) -> list[str]:
    if not text_cache_dir.exists():
        return []
    return sorted(p.stem for p in text_cache_dir.glob("*.json"))


def iter_cached_payloads(text_cache_dir: Path) -> Iterator[dict[str, object]]:
    if not text_cache_dir.exists():
        return iter(())
    for path in sorted(text_cache_dir.glob("*.json")):
        yield json.loads(path.read_text(encoding="utf-8"))
