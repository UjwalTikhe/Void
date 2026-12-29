from __future__ import annotations
from pydantic import BaseModel

from app.db.repositories.conversation_repository import ChatAttachment
from app.engines.charts.schemas import ChartResult, ChartSelection

class ChatRequest(BaseModel):
    project_id: str
    message: str
    dataset_id: str | None = None
    expertise_level: str = 'beginner'
    # Chart plug: set when the message is about a chart already on screen.
    chart_id: str | None = None
    selection: ChartSelection | None = None
    # Chart plug: set when the chart should be read from Power BI instead of a file.
    workspace_id: str | None = None
    powerbi_dataset_id: str | None = None

class ChatResponse(BaseModel):
    message: str
    role: str = 'assistant'
    grounded: bool = True
    citations: list[str] = []
    conversation_id: str = ''
    chart: ChartResult | None = None
    chart_note: str | None = None
    attachment: ChatAttachment | None = None
    suggestions: list[str] = []
