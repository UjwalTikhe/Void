from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class OKFSource(BaseModel):
    """Provenance tracking following Open Knowledge Format v0.2."""
    resource: str
    page: int | None = None
    title: str | None = None
    author: str | None = None
    last_modified: str | None = None

    def display_citation(self) -> str:
        parts = [self.title or self.resource]
        if self.page is not None:
            parts.append(f"p. {self.page}")
        return " (".join(parts) + (")" if self.page is not None else "")


class OKFException(BaseModel):
    """Exception / Override definition linked to a primary knowledge rule."""
    id: str
    title: str
    condition: str
    override_action: str
    severity: Literal["critical", "warning", "info"] = "critical"
    source: OKFSource | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class OKFConcept(BaseModel):
    """Conformant Open Knowledge Format (OKF v0.2) Concept."""
    id: str
    type: str  # e.g. "Data Science Guideline", "Algorithm Rule", "Exception"
    title: str
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    sources: list[OKFSource] = Field(default_factory=list)
    applies_to: list[str] = Field(default_factory=list)
    exceptions: list[OKFException] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)
    body: str = ""
    trust_tier: Literal["unverified", "machine-confirmed", "human-reviewed"] = "human-reviewed"
    metadata: dict[str, Any] = Field(default_factory=dict)


class OKFFusedDocument(BaseModel):
    """Fused Knowledge Object (Document X).
    Unifies base guidelines with cross-page / distant exceptions into a
    single, coherent chunk that prevents naive RAG retrieval omission.
    """
    id: str
    concept_id: str
    title: str
    rule_summary: str
    fused_content: str
    base_sources: list[OKFSource] = Field(default_factory=list)
    exception_sources: list[OKFSource] = Field(default_factory=list)
    exceptions: list[OKFException] = Field(default_factory=list)
    active_triggers: list[str] = Field(default_factory=list)
    has_exceptions: bool = True
    metadata: dict[str, Any] = Field(default_factory=dict)


class OKFFusionReport(BaseModel):
    """Audit report from the OKF Knowledge Fusion engine."""
    total_concepts: int = 0
    total_rules: int = 0
    total_exceptions: int = 0
    fused_documents_count: int = 0
    cross_page_links: list[dict[str, Any]] = Field(default_factory=list)
