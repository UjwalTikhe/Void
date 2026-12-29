from __future__ import annotations
import json

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse, StreamingResponse
from app.agents.exports import export_directory
from app.core.dependencies import get_current_active_user, get_database
from app.core.exceptions import AuthorizationError, NotFoundError
from app.db.repositories.project_repository import ProjectRepository
from app.db.repositories.user_repository import UserModel
from app.engines.chat.schemas import ChatRequest, ChatResponse
from app.engines.chat.service import ChatService
from app.db.repositories.conversation_repository import ConversationRepository

router = APIRouter(prefix='/chat', tags=['Chat'])

async def _assert_project_access(project_id: str, current_user: UserModel, db) -> None:
    """Answers are grounded in this project's analyses, so access must be checked."""
    project = await ProjectRepository(db).get(project_id)
    if not project:
        raise NotFoundError("Project not found")
    if project.user_id != str(current_user.id):
        raise AuthorizationError("Access denied")

def _response_for(result, conversation_id: str) -> ChatResponse:
    return ChatResponse(
        message=result.content,
        role=result.role,
        grounded=result.grounded,
        citations=result.citations,
        conversation_id=conversation_id,
        chart=result.chart,
        chart_note=result.chart_note,
        attachment=result.attachment,
        suggestions=getattr(result, 'suggestions', []),
    )


@router.post('/', response_model=ChatResponse)
async def send_message(
    request: ChatRequest,
    current_user = Depends(get_current_active_user),
    db = Depends(get_database),
):
    await _assert_project_access(request.project_id, current_user, db)

    service = ChatService(db)
    result = await service.chat(
        project_id=request.project_id,
        user_id=str(current_user.id),
        message=request.message,
        dataset_id=request.dataset_id,
        expertise_level=getattr(current_user, 'expertise_level', 'beginner'),
        chart_id=request.chart_id,
        selection=request.selection,
        workspace_id=request.workspace_id,
        powerbi_dataset_id=request.powerbi_dataset_id,
    )

    conv_id = getattr(service, 'last_conversation_id', '') or ''
    if not conv_id:
        repo = ConversationRepository(db)
        conv = await repo.find_by_project(request.project_id, str(current_user.id))
        conv_id = str(conv.id) if conv else ''

    return _response_for(result, conv_id)


@router.post('/stream')
async def stream_message(
    request: ChatRequest,
    current_user = Depends(get_current_active_user),
    db = Depends(get_database),
):
    """Same turn as ``POST /chat/``, sent as server-sent events while it happens.

    A grounded answer can take minutes on local inference; the stages and the
    sentences arrive as they are produced instead of all at the end.
    """
    await _assert_project_access(request.project_id, current_user, db)
    service = ChatService(db)
    user_id = str(current_user.id)
    expertise = getattr(current_user, 'expertise_level', 'beginner')

    async def events():
        async for event in service.stream_chat(
            project_id=request.project_id,
            user_id=user_id,
            message=request.message,
            dataset_id=request.dataset_id,
            expertise_level=expertise,
            chart_id=request.chart_id,
            selection=request.selection,
            workspace_id=request.workspace_id,
            powerbi_dataset_id=request.powerbi_dataset_id,
        ):
            if event["type"] == "chart":
                chart = event["chart"]
                payload = {
                    "type": "chart",
                    "chart": chart.model_dump(mode="json") if chart else None,
                    "chart_note": event["chart_note"],
                }
            elif event["type"] == "done":
                payload = {
                    "type": "done",
                    **_response_for(event["message"], event["conversation_id"]).model_dump(mode="json"),
                }
            else:
                payload = event
            yield f"data: {json.dumps(payload)}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get('/exports/{filename}')
async def download_export(
    filename: str,
    current_user = Depends(get_current_active_user),
):
    """Serve one generated file, only from the folder belonging to this user."""
    directory = export_directory(str(current_user.id)).resolve()
    path = (directory / filename).resolve()
    if path.parent != directory or not path.is_file():
        raise NotFoundError("That file is no longer available. Ask for the export again.")

    media = "text/csv" if path.suffix == ".csv" else (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    return FileResponse(path, media_type=media, filename=path.name)

@router.get('/{project_id}/history')
async def get_conversation_history(
    project_id: str,
    current_user = Depends(get_current_active_user),
    db = Depends(get_database),
):
    repo = ConversationRepository(db)
    conv = await repo.find_by_project(project_id, str(current_user.id))
    if not conv:
        return {'messages': []}
    return {'messages': conv.messages[-50:], 'conversation_id': str(conv.id)}

@router.delete('/{project_id}/history')
async def clear_conversation(
    project_id: str,
    current_user = Depends(get_current_active_user),
    db = Depends(get_database),
):
    repo = ConversationRepository(db)
    conv = await repo.find_by_project(project_id, str(current_user.id))
    if conv:
        await repo.delete(str(conv.id))
    return {'status': 'cleared'}
