from __future__ import annotations
from pydantic import BaseModel

class ExplanationSection(BaseModel):
    section_id: str  # e.g. 'dataset_overview', 'quality_assessment', 'target_rationale', etc.
    title: str
    content: str  # markdown formatted explanation
    confidence: float = 1.0  # 0-1 confidence in this explanation
    grounded: bool = True  # whether this passed groundedness check
    citations: list[str] = []  # references to data points or catalogue entries
    expertise_level: str = 'beginner'  # beginner/intermediate/expert

class ExplanationReport(BaseModel):
    dataset_id: str
    sections: list[ExplanationSection] = []
    overall_narrative: str = ''  # a cohesive summary tying everything together
    expertise_level: str = 'beginner'
    language: str = 'en'
    generation_model: str = ''
    total_tokens_used: int = 0
