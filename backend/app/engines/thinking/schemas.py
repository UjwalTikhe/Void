from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
from enum import Enum

class ThinkingStepType(str, Enum):
    PROBLEM_DECOMPOSITION = "problem_decomposition"
    CONTEXTUAL_ANALYSIS = "contextual_analysis"
    KNOWLEDGE_RETRIEVAL = "knowledge_retrieval"
    SOLUTION_FORMULATION = "solution_formulation"
    EXPLANATION_PLANNING = "explanation_planning"
    RESPONSE_STRUCTURING = "response_structuring"
    QUALITY_CHECK = "quality_check"

class ThinkingStep(BaseModel):
    """Individual step in the AI's thinking process."""
    step_type: ThinkingStepType
    content: str
    timestamp: datetime
    confidence: float  # 0.0 to 1.0
    alternatives: List[str] = []  # Alternative approaches considered

class ThinkingProcess(BaseModel):
    """Complete thinking process for a single user query."""
    user_query: str
    steps: List[ThinkingStep]
    final_reasoning: str
    confidence_score: float
    needs_search: bool = False
    search_queries: List[str] = []
    created_at: datetime
    
    def add_step(self, step_type: ThinkingStepType, content: str, confidence: float = 0.8, alternatives: List[str] = None):
        """Add a thinking step to the process."""
        step = ThinkingStep(
            step_type=step_type,
            content=content,
            timestamp=datetime.now(),
            confidence=confidence,
            alternatives=alternatives or []
        )
        self.steps.append(step)
    
    def get_summary(self) -> str:
        """Get a human-readable summary of the thinking process."""
        summary = f"Thinking Process for: '{self.user_query}'\n\n"
        for i, step in enumerate(self.steps, 1):
            summary += f"{i}. {step.step_type.value.replace('_', ' ').title()}\n"
            summary += f"   {step.content}\n"
            summary += f"   Confidence: {step.confidence:.2f}\n"
            if step.alternatives:
                summary += f"   Alternatives considered: {', '.join(step.alternatives)}\n"
            summary += "\n"
        return summary