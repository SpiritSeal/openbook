"""ChromaDB search helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import chromadb
from chromadb.api import ClientAPI
from chromadb.utils import embedding_functions

from .config import AppConfig
from .models import ParagraphRange, SearchHit


@dataclass(slots=True)
class SearchBackend:
    config: AppConfig
    client: ClientAPI
    embedding_function: object
    collection: chromadb.api.models.Collection.Collection

    @classmethod
    def from_config(cls, config: AppConfig) -> "SearchBackend":
        config.chroma_path.mkdir(parents=True, exist_ok=True)
        client = chromadb.PersistentClient(path=str(config.chroma_path))
        embedding_function = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=config.model_name
        )
        collection = client.get_or_create_collection(
            name=config.collection_name,
            embedding_function=embedding_function,
        )
        return cls(
            config=config,
            client=client,
            embedding_function=embedding_function,
            collection=collection,
        )

    def query(self, text: str, top_k: int | None = None) -> dict[str, Sequence]:  # type: ignore[override]
        top_k_resolved = top_k or self.config.top_k_default
        return self.collection.query(query_texts=[text], n_results=top_k_resolved)

    def query_hits(self, text: str, top_k: int | None = None) -> list[SearchHit]:
        result = self.query(text, top_k=top_k)
        metadatas = result.get("metadatas", [])
        if not metadatas:
            return []
        metadata_list = metadatas[0] or []
        documents = result.get("documents", [[]])
        distances = result.get("distances", [[]])
        docs = documents[0] if documents else []
        dists = distances[0] if distances else []
        hits: list[SearchHit] = []
        for idx, metadata in enumerate(metadata_list):
            if not metadata:
                continue
            excerpt = docs[idx] if idx < len(docs) else ""
            score = float(dists[idx]) if idx < len(dists) else 0.0
            hits.append(
                SearchHit(
                    paper_id=str(metadata.get("paper_id")),
                    paper_title=str(metadata.get("paper_title", "Unknown")),
                    source_path=str(metadata.get("source_path", "")),
                    chunk_index=int(metadata.get("chunk_index", 0)),
                    range=ParagraphRange(
                        start=int(metadata.get("paragraph_start", 0)),
                        end=int(metadata.get("paragraph_end", 0)),
                    ),
                    excerpt=excerpt,
                    score=float(score),
                )
            )
        return hits

    def count(self) -> int:
        return self.collection.count()

    def delete_all(self) -> None:
        self.client.delete_collection(self.config.collection_name)
        self.collection = self.client.get_or_create_collection(
            name=self.config.collection_name,
            embedding_function=self.embedding_function,
        )
