"""Stage 1 - ingest: turn every knowledge source into retrievable chunks."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Iterable

from app.knowledge.data_analytics_knowledge import DATA_ANALYTICS_KNOWLEDGE_BASE
from app.rag.chunker import chunk_algorithm, chunk_archetype
from app.rag.schemas import RAGChunk

logger = logging.getLogger(__name__)

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent.parent / "knowledge"

_HEADING = re.compile(r"^(#{1,3})[ \t]+(.+?)[ \t]*$", re.MULTILINE)


def _pieces(body: str, max_chars: int) -> list[str]:
    if len(body) <= max_chars:
        return [body] if body.strip() else []

    pieces: list[str] = []
    current = ""
    for paragraph in body.split("\n\n"):
        if current and len(current) + len(paragraph) + 2 > max_chars:
            pieces.append(current.strip())
            current = paragraph
        else:
            current = f"{current}\n\n{paragraph}" if current else paragraph
    if current.strip():
        pieces.append(current.strip())
    return pieces


def chunk_markdown(
    text: str,
    source: str,
    max_chars: int = 1400,
    id_prefix: str | None = None,
) -> list[RAGChunk]:
    """Split on headings, not on a character count.

    A fixed-width slice cuts a rule away from the exception that qualifies it,
    which is the failure the OKF layer exists to prevent. Each chunk therefore
    carries its full heading path and as much of one section as fits.
    """
    prefix = id_prefix or source
    chunks: list[RAGChunk] = []
    marks = list(_HEADING.finditer(text))
    if not marks:
        return [
            RAGChunk(id=f"{prefix}_0", content=piece, source=source, metadata={"section": ""})
            for piece in _pieces(text, max_chars)
        ]

    path: list[tuple[int, str]] = []
    for index, mark in enumerate(marks):
        level = len(mark.group(1))
        title = mark.group(2).strip()
        if level == 1:
            # The document title belongs to the source, not to every section.
            path.clear()
        else:
            while path and path[-1][0] >= level:
                path.pop()
            path.append((level, title))

        end = marks[index + 1].start() if index + 1 < len(marks) else len(text)
        body = text[mark.end():end].strip()
        if not body:
            continue

        section = " > ".join(name for _, name in path)
        for piece in _pieces(body, max_chars):
            chunks.append(RAGChunk(
                id=f"{prefix}_{len(chunks)}",
                content=f"{section}\n{piece}",
                source=source,
                metadata={"section": section, "heading": title},
            ))

    return chunks


def dossier_chunks(directory: Path) -> list[RAGChunk]:
    """One dataset's compiled dossiers, kept separate from the shared corpus."""
    if not directory.is_dir():
        return []

    dataset_id = directory.name
    project_id = directory.parent.name
    chunks: list[RAGChunk] = []
    for path in sorted(directory.glob("*.md")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            logger.error("Could not read dataset dossier %s: %s", path, exc)
            continue
        for chunk in chunk_markdown(text, "dataset_dossier", id_prefix=f"dossier_{project_id}_{dataset_id}"):
            chunk.metadata["project_id"] = project_id
            chunk.metadata["dataset_id"] = dataset_id
            chunk.metadata["file"] = path.name
            chunks.append(chunk)
    return chunks


def load_chunks(
    *,
    okf_chunks: Iterable[RAGChunk] = (),
    knowledge_dir: Path | str | None = None,
) -> list[RAGChunk]:
    """Every shared source the index is built from, in one list.

    Missing or unreadable sources are logged and skipped: a chat turn must still
    work when one knowledge file is absent.
    """
    root = Path(knowledge_dir) if knowledge_dir else KNOWLEDGE_DIR
    chunks: list[RAGChunk] = []

    catalogues = (
        (root / "algorithms" / "catalogue.json", "algorithms", chunk_algorithm),
        (root / "archetypes" / "corpus.json", "archetypes", chunk_archetype),
    )
    for path, key, chunker in catalogues:
        if not path.exists():
            logger.warning("Knowledge file missing: %s", path)
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            logger.error("Could not read %s: %s", path, exc)
            continue
        for item in data.get(key, []):
            chunks.extend(chunker(item))

    chunks.extend(chunk_markdown(DATA_ANALYTICS_KNOWLEDGE_BASE, "analytics_handbook"))
    chunks.extend(okf_chunks)

    return chunks