"""Retrieval-augmented generation over the markdown knowledge base, stored in pgvector."""

import logging
import re
import threading
from pathlib import Path
from typing import Optional

import numpy as np
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.knowledge import KnowledgeChunk
from app.schemas.recommendation import ChunkResponse, RagStatsResponse

logger = logging.getLogger(__name__)

CHUNK_SIZE = 600
CHUNK_OVERLAP = 120
KNOWLEDGE_SUBDIRS = ("workouts", "diet")
_HEADING_RE = re.compile(r"^(#{1,3})\s+(.*\S)\s*$")


class RagService:
    def __init__(self, model_name: str, dimension: int) -> None:
        self._model_name = model_name
        self._dimension = dimension
        self._model = None
        self._model_lock = threading.Lock()
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    # ------------------------------------------------------------------ embeddings

    def _get_model(self):
        if self._model is None:
            with self._model_lock:
                if self._model is None:
                    from sentence_transformers import SentenceTransformer

                    logger.info("Loading embedding model %s", self._model_name)
                    model = SentenceTransformer(self._model_name, device="cpu")
                    actual = model.get_sentence_embedding_dimension()
                    if actual != self._dimension:
                        raise RuntimeError(
                            f"Embedding model produces {actual}-d vectors but the schema expects {self._dimension}"
                        )
                    self._model = model
        return self._model

    def embed(self, texts: list[str]) -> np.ndarray:
        return self._get_model().encode(
            texts,
            batch_size=32,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )

    # ------------------------------------------------------------------ ingestion

    @staticmethod
    def _determine_category(filepath: Path) -> str:
        parts = {p.lower() for p in filepath.parts}
        if "diet" in parts:
            return "diet"
        if "workouts" in parts:
            return "workout"
        raise ValueError(f"Cannot determine knowledge category for {filepath}")

    def _chunk_markdown(self, text: str, source: str) -> list[dict[str, Optional[str]]]:
        """Split markdown into ~600-char chunks (120 overlap), tagging each with its heading path.

        Text is first divided at headings so a chunk never straddles two sections; each
        section body is then split recursively (paragraph, line, sentence, word).
        """
        sections: list[tuple[Optional[str], list[str]]] = []
        h2: Optional[str] = None
        h3: Optional[str] = None
        current: list[str] = []

        def flush() -> None:
            if any(line.strip() for line in current):
                label = " > ".join(h for h in (h2, h3) if h) or None
                sections.append((label, list(current)))
            current.clear()

        for line in text.splitlines():
            match = _HEADING_RE.match(line)
            if match:
                flush()
                level, title = len(match.group(1)), match.group(2).strip()
                if level == 2:
                    h2, h3 = title, None
                elif level == 3:
                    h3 = title
                # Level-1 headings are document titles; they don't start a new section label.
                continue
            current.append(line)
        flush()

        chunks: list[dict[str, Optional[str]]] = []
        for label, lines in sections:
            body = "\n".join(lines).strip()
            for piece in self._splitter.split_text(body):
                piece = piece.strip()
                if piece:
                    chunks.append({"section": label, "content": piece, "source": source})
        return chunks

    def ingest_knowledge_base(self, db: Session, path: str) -> tuple[int, int]:
        """Chunk, embed and insert every markdown file under workouts/ and diet/.

        Returns (files_indexed, chunks_indexed). The caller owns the transaction boundary
        only in the sense that this method commits once at the end.
        """
        root = Path(path)
        files = sorted(f for sub in KNOWLEDGE_SUBDIRS for f in (root / sub).glob("*.md"))
        if not files:
            raise FileNotFoundError(f"No markdown files found under {root.resolve()}/{{workouts,diet}}")

        records: list[dict] = []
        for file in files:
            category = self._determine_category(file.relative_to(root))
            pieces = self._chunk_markdown(file.read_text(encoding="utf-8"), file.name)
            for index, piece in enumerate(pieces):
                records.append(
                    {
                        "category": category,
                        "source": file.name,
                        "section": piece["section"],
                        "content": piece["content"],
                        "chunk_index": index,
                        "total_chunks": len(pieces),
                    }
                )

        # Embed the heading path together with the text so retrieval benefits from section context.
        vectors = self.embed([f"{r['section'] or ''}\n{r['content']}".strip() for r in records])
        db.add_all(KnowledgeChunk(**r, embedding=v) for r, v in zip(records, vectors))
        db.commit()
        logger.info("Indexed %d chunks from %d knowledge files", len(records), len(files))
        return len(files), len(records)

    def reindex(self, db: Session, path: str) -> tuple[int, int]:
        """Replace all chunks with a fresh ingestion, atomically."""
        try:
            db.execute(delete(KnowledgeChunk))
            return self.ingest_knowledge_base(db, path)
        except Exception:
            db.rollback()
            raise

    # ------------------------------------------------------------------ retrieval

    def query(self, db: Session, query_text: str, max_results: int = 5, min_score: float = 0.5) -> list[ChunkResponse]:
        query_vec = self.embed([query_text])[0]
        distance = KnowledgeChunk.embedding.cosine_distance(query_vec)  # pgvector `<=>`
        stmt = (
            select(KnowledgeChunk, distance.label("distance"))
            .where(1 - distance >= min_score)
            .order_by(distance)
            .limit(max_results)
        )
        results = []
        for chunk, dist in db.execute(stmt):
            item = ChunkResponse.model_validate(chunk)
            item.score = round(1 - float(dist), 4)
            results.append(item)
        return results

    def retrieve_context(self, db: Session, activity_type: str, query: Optional[str] = None, max_results: int = 6) -> str:
        """Format the best-matching passages as numbered, cited context for the LLM."""
        readable = activity_type.replace("_", " ").lower()
        query = query or (
            f"{readable} workout technique, recovery, nutrition, protein, carbohydrates and hydration advice"
        )
        chunks = self.query(db, query, max_results=max_results, min_score=0.2)
        if not chunks:
            return ""
        blocks = []
        for i, chunk in enumerate(chunks, start=1):
            heading = f" — {chunk.section}" if chunk.section else ""
            blocks.append(f"[{i}] ({chunk.source}{heading})\n{chunk.content}")
        return "\n\n".join(blocks)

    def get_stats(self, db: Session) -> RagStatsResponse:
        by_category = dict(db.execute(select(KnowledgeChunk.category, func.count()).group_by(KnowledgeChunk.category)).all())
        by_source = dict(db.execute(select(KnowledgeChunk.source, func.count()).group_by(KnowledgeChunk.source)).all())
        return RagStatsResponse(
            total_chunks=sum(by_category.values()),
            by_category=by_category,
            by_source=by_source,
        )


rag_service = RagService(settings.embedding_model, settings.embedding_dimension)
