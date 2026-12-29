"""GenData — Synthetic ML Dataset Generation Engine.

This package provides the core data-generation pipeline for the GenData
extension: intent parsing, deterministic dataset synthesis, and code
transparency.
"""

from app.services.gendata.intent_parser import IntentParser, GenerationIntent
from app.services.gendata.generators import DatasetGenerator, GenerationResult
from app.services.gendata.code_synthesizer import CodeSynthesizer

__all__ = [
    "IntentParser",
    "GenerationIntent",
    "DatasetGenerator",
    "GenerationResult",
    "CodeSynthesizer",
]
