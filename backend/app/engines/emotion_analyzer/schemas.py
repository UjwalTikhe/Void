from pydantic import BaseModel
from typing import Literal, Optional

class EmotionState(BaseModel):
    """Represents the detected emotional state of the user."""
    primary_emotion: Literal["confident", "curious", "confused", "frustrated", "overwhelmed", "neutral"]
    confidence_level: float  # 0.0 to 1.0
    urgency_level: float  # 0.0 to 1.0
    needs_encouragement: bool
    needs_simplification: bool
    detected_cues: list[str]

class UserIntent(BaseModel):
    """Represents the interpreted intent behind user's message."""
    intent_type: Literal["direct_question", "exploration", "clarification", "complaint", "help_request", "casual_chat"]
    specificity: Literal["very_specific", "somewhat_specific", "vague", "very_vague"]
    technical_depth: Literal["none", "basic", "intermediate", "advanced"]
    topic_area: Optional[str]  # e.g., "data_cleaning", "model_selection", "result_interpretation"
    missing_information: list[str]  # What information we need to better help them

class EmotionAnalysisResult(BaseModel):
    """Combined analysis of user's emotional state and intent."""
    emotion: EmotionState
    intent: UserIntent
    recommended_response_style: Literal["encouraging", "educational", "technical", "empathetic", "casual", "urgent"]
    suggested_follow_up: Optional[str]
