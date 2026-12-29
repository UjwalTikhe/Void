from __future__ import annotations
from datetime import datetime, timezone
from pydantic import BaseModel, Field
from app.db.base_repository import BaseMongoModel, BaseMongoRepository
from app.engines.charts.schemas import ChartResult

class ChatAttachment(BaseModel):
    """A file the assistant generated for this turn, kept so history can re-offer it."""
    filename: str
    format: str
    row_count: int
    column_count: int = 0
    download_url: str


class ChatMessage(BaseModel):
    role: str  # 'user' or 'assistant'
    content: str
    timestamp: datetime
    grounded: bool = True
    citations: list[str] = []
    thinking_process: dict | None = None  # AI's thinking process (visible to users)
    search_performed: bool = False  # Whether internet search was performed
    confidence_score: float | None = None  # AI's confidence in the response
    # Chart plug: a chart the assistant drew for this turn, kept so history
    # redraws exactly what the reader saw.
    chart: ChartResult | None = None
    chart_note: str | None = None
    attachment: ChatAttachment | None = None
    # What the tools measured on this turn. Kept so a later answer can rest on
    # the measurement without inheriting the prose that described it.
    observations: str = ""
    # Follow-up suggestions for the user (deterministic, not LLM-generated).
    suggestions: list[str] = []

class ConversationModel(BaseMongoModel):
    user_id: str
    project_id: str
    dataset_id: str | None = None
    messages: list[ChatMessage] = []
    context_summary: str = ''
    
class ConversationRepository(BaseMongoRepository[ConversationModel]):
    def __init__(self, db):
        super().__init__(db, 'conversations', ConversationModel)
    
    async def find_by_project(self, project_id: str, user_id: str) -> ConversationModel | None:
        docs = await self.list({'project_id': project_id, 'user_id': user_id}, 0, 1)
        return docs[0] if docs else None
    
    async def append_message(self, conversation_id: str, message: ChatMessage) -> None:
        from bson import ObjectId
        await self.collection.update_one(
            {'_id': ObjectId(conversation_id)},
            {
                '$push': {'messages': message.model_dump()},
                '$set': {'updated_at': datetime.now(timezone.utc)}
            }
        )

    async def update_dataset(self, conversation_id: str, dataset_id: str) -> None:
        """Persist the resolved dataset so future turns skip the lookup."""
        from bson import ObjectId
        await self.collection.update_one(
            {'_id': ObjectId(conversation_id)},
            {'$set': {'dataset_id': dataset_id, 'updated_at': datetime.now(timezone.utc)}}
        )
