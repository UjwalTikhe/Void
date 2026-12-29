"""Stage 6 - compose: a cited, budgeted knowledge block for the prompt."""

from __future__ import annotations

from app.rag.schemas import RAGChunk

CITATION_RULES = (
    "Cite the labels [K1], [K2] and so on beside the claims they support. "
    "Use only figures that appear above or in the verified analysis. "
    "Where a passage lists an exception that this dataset triggers, follow the "
    "exception instead of the general guidance."
)


def short_label(chunk: RAGChunk) -> str:
    """The compact name shown to the reader as a source chip."""
    metadata = chunk.metadata
    if chunk.source == "okf_fused_bundle":
        title = str(metadata.get("title") or "Guideline")
        pages = [*(metadata.get("base_pages") or []), *(metadata.get("exception_pages") or [])]
        if pages:
            return f"{title} (p. {', '.join(str(page) for page in pages)})"
        return title
    if metadata.get("name"):
        return str(metadata["name"])
    if chunk.source == "dataset_dossier":
        stem = str(metadata.get("file", "")).removesuffix(".md")
        return stem.split("_", 1)[-1].replace("_", " ").capitalize() or "Dataset dossier"
    section = str(metadata.get("section") or "")
    if section:
        return section.split(" > ")[-1]
    return chunk.source.replace("_", " ").capitalize()


def full_source(chunk: RAGChunk) -> str:
    """Full provenance, including the page an exception came from."""
    metadata = chunk.metadata
    if chunk.source == "okf_fused_bundle":
        parts = [*(metadata.get("base_sources") or []), *(metadata.get("exception_sources") or [])]
        return "; ".join(dict.fromkeys(parts)) or "OKF guideline bundle"
    if chunk.source == "algorithm_catalogue":
        return f"Model catalogue: {metadata.get('name') or metadata.get('algo_id', '')}"
    if chunk.source == "archetype_corpus":
        return f"Dataset archetype corpus: {metadata.get('name') or metadata.get('arch_id', '')}"
    if chunk.source == "dataset_dossier":
        return f"Dataset dossier: {metadata.get('file', '')}"
    section = metadata.get("section")
    return f"Analytics handbook: {section}" if section else "Analytics handbook"


def compose_context(
    chunks: list[RAGChunk],
    char_budget: int = 6000,
) -> tuple[str, list[str]]:
    """Render the ranked chunks as numbered, citable passages.

    Whole passages are preferred over cut ones: half an exception is worse than
    no exception. Only when nothing fits at all is the first passage trimmed.
    """
    if not chunks:
        return "", []

    blocks: list[str] = []
    citations: list[str] = []
    used = 0

    for index, chunk in enumerate(chunks, start=1):
        header = f"[K{index}] {short_label(chunk)} - {full_source(chunk)}"
        body = chunk.content.strip()
        block = f"{header}\n{body}"

        if used + len(block) > char_budget:
            if not blocks:
                room = max(char_budget - len(header) - 1, 0)
                blocks.append(f"{header}\n{body[:room]}")
                citations.append(short_label(chunk))
            break

        blocks.append(block)
        citations.append(short_label(chunk))
        used += len(block) + 2

    if not blocks:
        return "", []

    text = "Retrieved knowledge for this question:\n\n" + "\n\n".join(blocks) + "\n\n" + CITATION_RULES
    # Two passages can share a name (an overview and its technical detail); the
    # reader should see one source chip, not the same chip twice.
    return text, list(dict.fromkeys(citations))