from __future__ import annotations
import asyncio
import contextvars
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import AsyncIterator

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.config import settings
from app.core.exceptions import DataMentorException, LLMProviderError
from app.agents import AgentContext, AgentLoop, AgentTurn, ToolRouter, build_registry
from app.agents.tools import sql_in, wants_an_export
from app.db.repositories.conversation_repository import (
    ConversationRepository,
    ConversationModel,
    ChatAttachment,
    ChatMessage,
)
from app.db.repositories.analysis_repository import (
    AnalysisRepository,
    AnalysisResultModel,
)
from app.db.repositories.dataset_repository import DatasetRepository
from app.db.repositories.profile_repository import ProfileRepository
from app.engines.charts.schemas import ChartResult, ChartSelection
from app.engines.charts.service import ChartService
from app.engines.charts.spec_builder import looks_like_a_chart_edit, wants_a_chart
from app.llm.base import BaseLLMProvider
from app.llm.factory import get_llm_provider
from app.llm.guardrails import SYSTEM_PROMPT_BASE, validate_response
from app.llm.schemas import LLMMessage, LLMRequest
from app.rag.embeddings import EmbeddingService
from app.rag.rerank import DatasetSignals
from app.rag.retriever import RAGRetriever, rag_retriever
from app.rag.verify import (
    NO_MODEL_NOTE,
    admits_simulation,
    correct_artifact_claims,
    denies_access,
    has_open_fence,
    is_performance_claim,
    split_complete_sentences,
    strip_ascii_chart,
    strip_performance_claims,
    strip_tool_scaffolding,
    strip_unsupported_figures,
    verify_answer,
)
from app.engines.emotion_analyzer import EmotionAnalyzerService

logger = logging.getLogger(__name__)


_SHARED_EMOTION_ANALYZER = EmotionAnalyzerService()
_CURRENT_EMOTION: contextvars.ContextVar[object | None] = contextvars.ContextVar(
    "datamentor_current_emotion", default=None
)


def _fit_prompt_budget(
    system_prompt: str,
    history: list[LLMMessage],
    user_message: str,
    *,
    num_ctx: int | None = None,
) -> list[LLMMessage]:
    """Keep system guardrails and the latest question inside the context window.

    Trims oldest conversation turns first so Ollama never silently drops the
    beginning of the system prompt (grounding rules and dataset measurements).
    """
    ctx_tokens = num_ctx or getattr(settings, "OLLAMA_NUM_CTX", 4096)
    max_tokens = getattr(settings, "OLLAMA_MAX_TOKENS", 768)
    # ~3.5 chars/token conservative estimate, reserving room for model output.
    budget_chars = max(2000, int((ctx_tokens - min(max_tokens, ctx_tokens // 3)) * 3.5))
    fixed_chars = len(system_prompt) + len(user_message)
    kept: list[LLMMessage] = []
    used = fixed_chars
    for msg in reversed(history):
        cost = len(msg.content) + 20
        if used + cost > budget_chars:
            break
        kept.append(msg)
        used += cost
    kept.reverse()
    return [LLMMessage(role="system", content=system_prompt), *kept, LLMMessage(role="user", content=user_message)]


@dataclass
class PreparedTurn:
    """Everything one turn gathered before the answer is worded.

    Both the single-response and the streaming path fill this the same way, so
    they cannot drift apart on grounding, tools or verification.
    """

    conversation_id: str = ""
    grounded_context: str = ""
    citations: list[str] = field(default_factory=list)
    history: list[LLMMessage] = field(default_factory=list)
    llm_messages: list[LLMMessage] = field(default_factory=list)
    chart: ChartResult | None = None
    chart_note: str | None = None
    turn: AgentTurn = field(default_factory=AgentTurn)
    knowledge_citations: int = 0
    has_grounding: bool = False
    evidence: str = ""
    emotion_analysis: object | None = None


def _without_performance_claim(sentence: str) -> tuple[str, int]:
    """Drop a streamed sentence that reports a score, keeping its whitespace."""
    if not is_performance_claim(sentence.strip()):
        return sentence, 0
    return sentence[len(sentence.rstrip()):], 1


async def _as_stream(text: str) -> AsyncIterator[str]:
    yield text


def _history_content(prior: ChatMessage) -> str:
    """What an earlier turn contributes to the next prompt.

    A small model copies its own last answer. When that answer denied the data or
    admitted inventing results, the measurements behind it are sent instead, so
    the mistake is not rehearsed as though it were the truth.
    """
    if prior.role != "assistant":
        return prior.content
    if not (admits_simulation(prior.content) or denies_access(prior.content)):
        return prior.content
    return (prior.observations or "").strip()


class ChatService:
    def __init__(self, db: AsyncIOMotorDatabase, retriever: RAGRetriever | None = None):
        self.db = db
        self.conversations = ConversationRepository(db)
        self.analyses = AnalysisRepository(db)
        self.profiles = ProfileRepository(db)
        self.emotion_analyzer = _SHARED_EMOTION_ANALYZER
        self.charts = ChartService(db)
        # Shared across turns: the index and embedding cache are built once, not per question.
        self.retriever = retriever if retriever is not None else rag_retriever
        self.tools = build_registry()
        self.router = ToolRouter(self.tools, embedder=self.retriever.embedding_service)
        self.agent = AgentLoop(self.tools, self.router, provider=self._planner_provider())
        self.last_conversation_id: str = ""

    @staticmethod
    def _planner_provider() -> BaseLLMProvider | None:
        """The planner is optional: without a model the rules still route work."""
        try:
            return get_llm_provider()
        except LLMProviderError:
            return None
    
    def _build_grounded_context(
        self,
        analysis: AnalysisResultModel | None,
        dataset_id: str | None,
    ) -> tuple[str, list[str]]:
        """Render the stored analysis into prompt text plus citation labels.

        Returns ``(context_block, citations)``. The citations are column and
        algorithm names actually referenced, so the UI can show which parts of
        the dataset grounded the answer.
        """
        if analysis is None or analysis.status != "completed":
            return (
                "No completed analysis is available for this project yet. Be "
                "explicit about this and avoid inventing dataset details.",
                [],
            )

        citations: list[str] = []
        lines: list[str] = []

        target = analysis.target_column or analysis.suggested_target
        if target:
            citations.append(target)
            lines.append(f"- Target column: {target}")

        if analysis.problem_type or analysis.suggested_problem_type:
            ptype = analysis.problem_type or analysis.suggested_problem_type
            lines.append(f"- Detected problem type: {ptype}")

        if analysis.problems:
            lines.append("- Detected data problems:")
            for problem in analysis.problems[:5]:
                cols = problem.evidence_columns or []
                if cols:
                    citations.extend(cols)
                cols_txt = f" (columns: {', '.join(cols)})" if cols else ""
                lines.append(
                    f"  - [{problem.severity}] {problem.title}{cols_txt}"
                )

        if analysis.recommendations:
            lines.append("- Recommended approaches:")
            for rec in analysis.recommendations[:3]:
                citations.append(rec.name)
                reason = f" - {rec.reasons[0]}" if rec.reasons else ""
                lines.append(
                    f"  - {rec.name} (match {rec.match_score:.2f}){reason}"
                )
                if rec.caveats:
                    lines.append(f"    Caveat: {rec.caveats[0]}")

        if analysis.preprocessing_plan is not None:
            plan = analysis.preprocessing_plan
            steps = getattr(plan, "steps", None)
            if steps:
                lines.append("- Preprocessing steps required:")
                for step in steps[:6]:
                    title = getattr(step, "title", None) or getattr(step, "action", None)
                    cols = getattr(step, "columns", None) or []
                    cols_txt = f" (columns: {', '.join(cols)})" if cols else ""
                    lines.append(f"  - {title}{cols_txt}")

        if analysis.quality:
            quality = analysis.quality
            overall = quality.get("overall_score")
            if overall is not None:
                lines.append(f"- Overall quality score: {overall}")

        if not lines:
            return (
                "An analysis exists for this project but contains no "
                "conclusions to ground on.",
                [],
            )

        header = "Verified analysis results for this project:"
        if dataset_id:
            header += f"\n- Dataset ID: {dataset_id}"
        return (header + "\n" + "\n".join(lines), citations)

    def _build_system_prompt(
        self,
        grounded_context: str,
        expertise_level: str,
        emotion_analysis=None,
    ) -> str:
        """Combine the shared guardrails with per-request grounding and emotional context."""
        level = (expertise_level or "beginner").lower()
        if level not in {"beginner", "intermediate", "advanced", "expert"}:
            level = "beginner"

        base_prompt = (
            f"{SYSTEM_PROMPT_BASE}\n\n"
            f"The user's expertise level is '{level}'. Adapt your vocabulary "
            f"and depth of explanation accordingly.\n\n"
        )
        
        # Add emotional context if available
        if emotion_analysis:
            emotion = emotion_analysis.emotion
            intent = emotion_analysis.intent
            
            emotional_context = f"CURRENT USER STATE:\n"
            emotional_context += f"- Emotional state: {emotion.primary_emotion}\n"
            emotional_context += f"- Confidence level: {emotion.confidence_level:.2f}\n"
            emotional_context += f"- Intent: {intent.intent_type}\n"
            emotional_context += f"- Question specificity: {intent.specificity}\n"
            emotional_context += f"- Technical depth: {intent.technical_depth}\n"
            
            if emotion.needs_encouragement:
                emotional_context += "- This user needs encouragement and support.\n"
            if emotion.needs_simplification:
                emotional_context += "- This user needs simpler explanations and step-by-step guidance.\n"
            if emotion.urgency_level > 0.5:
                emotional_context += "- This user seems urgent or frustrated - be extra patient and helpful.\n"
            
            if intent.specificity in ["vague", "very_vague"]:
                emotional_context += "- The user's question is vague - help them clarify what they need.\n"
            
            if emotion_analysis.suggested_follow_up:
                emotional_context += f"- Consider asking: {emotion_analysis.suggested_follow_up}\n"
            
            base_prompt += emotional_context + "\n"
        
        base_prompt += (
            f"{grounded_context}\n\n"
            "Use the analysis above to ground your answer. If the analysis does "
            "not contain what is needed, say so plainly rather than guessing. "
            "Never state model performance metrics, since none have been "
            "computed."
        )
        
        return base_prompt

    async def chat(
        self,
        project_id: str,
        user_id: str,
        message: str,
        dataset_id: str | None = None,
        expertise_level: str = 'beginner',
        chart_id: str | None = None,
        selection: ChartSelection | None = None,
        workspace_id: str | None = None,
        powerbi_dataset_id: str | None = None,
    ) -> ChatMessage:
        prepared = PreparedTurn()
        # A single response has nowhere to show progress, so the stages are drained.
        async for _ in self._prepare_turn(
            prepared,
            project_id=project_id,
            user_id=user_id,
            message=message,
            dataset_id=dataset_id,
            expertise_level=expertise_level,
            chart_id=chart_id,
            selection=selection,
            workspace_id=workspace_id,
            powerbi_dataset_id=powerbi_dataset_id,
        ):
            pass

        content = await self._narrate(prepared)
        return await self._finalize(prepared, content)

    async def stream_chat(
        self,
        project_id: str,
        user_id: str,
        message: str,
        dataset_id: str | None = None,
        expertise_level: str = 'beginner',
        chart_id: str | None = None,
        selection: ChartSelection | None = None,
        workspace_id: str | None = None,
        powerbi_dataset_id: str | None = None,
    ) -> AsyncIterator[dict]:
        """Yield the turn as it happens: stages, the chart, then the answer.

        The last event is ``done`` and carries the verified reply, so a client
        that only keeps that one still gets exactly what ``chat`` would return.
        """
        prepared = PreparedTurn()
        pieces: list[str] = []
        try:
            async for stage in self._prepare_turn(
                prepared,
                project_id=project_id,
                user_id=user_id,
                message=message,
                dataset_id=dataset_id,
                expertise_level=expertise_level,
                chart_id=chart_id,
                selection=selection,
                workspace_id=workspace_id,
                powerbi_dataset_id=powerbi_dataset_id,
            ):
                yield {"type": "status", "label": stage}

            if prepared.chart is not None or prepared.chart_note:
                yield {
                    "type": "chart",
                    "chart": prepared.chart,
                    "chart_note": prepared.chart_note,
                }

            async for piece in self._stream_reply(prepared):
                pieces.append(piece)
                yield {"type": "token", "text": piece}

            reply = await self._finalize(prepared, "".join(pieces))
        except DataMentorException as exc:
            logger.info("Streaming turn stopped: %s", exc.detail)
            yield {"type": "error", "message": exc.detail}
            return
        except Exception as exc:  # a half-sent stream must still end cleanly
            logger.exception("Unexpected streaming failure: %s", exc)
            yield {
                "type": "error",
                "message": "The assistant could not finish this answer. Please try again.",
            }
            return

        yield {
            "type": "done",
            "message": reply,
            "conversation_id": prepared.conversation_id,
        }

    async def _prepare_turn(
        self,
        prepared: PreparedTurn,
        *,
        project_id: str,
        user_id: str,
        message: str,
        dataset_id: str | None,
        expertise_level: str,
        chart_id: str | None,
        selection: ChartSelection | None,
        workspace_id: str | None,
        powerbi_dataset_id: str | None,
    ) -> AsyncIterator[str]:
        """Fill ``prepared`` and yield a plain-language label for each stage."""
        yield "Reading your project"

        conversation = await self.conversations.find_by_project(project_id, user_id)
        if not conversation:
            conversation = await self.conversations.create(ConversationModel(
                user_id=user_id,
                project_id=project_id,
                dataset_id=dataset_id,
                messages=[],
                context_summary=''
            ))
        prepared.conversation_id = str(conversation.id)
        self.last_conversation_id = prepared.conversation_id

        # Snapshot prior messages before appending this turn to skip a duplicate DB re-fetch.
        prior_snapshot = list(conversation.messages)

        user_message = ChatMessage(
            role='user',
            content=message,
            timestamp=datetime.now(timezone.utc)
        )
        await self.conversations.append_message(prepared.conversation_id, user_message)

        # Chart plug: draw, edit or filter a chart before wording the reply,
        # so the answer can describe a picture that really exists.
        effective_dataset = dataset_id or conversation.dataset_id

        # Auto-resolve: if no dataset was specified, find the project's latest.
        if not effective_dataset:
            project_datasets = await DatasetRepository(self.db).find_by_project(project_id)
            if project_datasets:
                effective_dataset = str(project_datasets[0].id)
                logger.info("Auto-resolved dataset %s for project %s", effective_dataset, project_id)
                # Persist so future turns skip the lookup.
                if conversation and not conversation.dataset_id:
                    await self.conversations.update_dataset(prepared.conversation_id, effective_dataset)
        prepared.chart, prepared.chart_note = await self._chart_turn(
            project_id=project_id,
            user_id=user_id,
            message=message,
            dataset_id=effective_dataset,
            chart_id=chart_id,
            selection=selection,
            workspace_id=workspace_id,
            powerbi_dataset_id=powerbi_dataset_id,
        )

        # Analyze user emotion and intent for tone and temperature adaptation.
        emotion_analysis = self.emotion_analyzer.analyze(message)
        prepared.emotion_analysis = emotion_analysis
        logger.info(f"Emotion analysis: {emotion_analysis.emotion.primary_emotion}, "
                   f"Intent: {emotion_analysis.intent.intent_type}, "
                   f"Specificity: {emotion_analysis.intent.specificity}")

        # Fetch analysis and profile in parallel to reduce per-turn DB latency.
        if effective_dataset and prepared.chart is None and prepared.chart_note is None:
            analyses, profile = await asyncio.gather(
                self.analyses.find_by_project(project_id),
                self.profiles.find_by_dataset(effective_dataset),
            )
        else:
            analyses = await self.analyses.find_by_project(project_id)
            profile = None
        analysis = analyses[0] if analyses else None
        grounded_context, citations = self._build_grounded_context(analysis, effective_dataset)
        if profile is not None and "Verified analysis results" in grounded_context:
            grounded_context += (
                f"\n- Measured dataset shape: {profile.row_count} rows x "
                f"{profile.column_count} columns ({profile.missing_cells_percentage:.1f}% missing, "
                f"{profile.duplicate_rows} duplicates)"
            )

        stored_messages = prior_snapshot[-settings.LLM_HISTORY_TURNS * 2:]
        history: list[LLMMessage] = []
        for prior in stored_messages:
            if prior.role not in ("user", "assistant"):
                continue
            content = _history_content(prior)
            if content:
                history.append(LLMMessage(role=prior.role, content=content))

        # A chart turn already did the work, so the agent only runs when the
        # message was not about drawing or editing one.
        if prepared.chart is None and prepared.chart_note is None:
            yield "Searching project knowledge"
            knowledge = await self.retriever.search(
                message,
                DatasetSignals.from_sources(profile, analysis),
                project_id=project_id,
                dataset_id=effective_dataset or "",
            )
            prepared.knowledge_citations = len(knowledge.citations)
            if knowledge.context:
                grounded_context += "\n\n" + knowledge.context
                citations = list(dict.fromkeys(citations + knowledge.citations))

            yield "Running tools on your data"
            prepared.turn = await self.agent.run(
                message,
                AgentContext(
                    db=self.db,
                    user_id=user_id,
                    project_id=project_id,
                    message=message,
                    dataset_id=effective_dataset,
                ),
                history=history,
                context=grounded_context,
            )
            logger.info("Agent turn: %s", prepared.turn.reason)
            if prepared.turn.chart is not None:
                prepared.chart = prepared.turn.chart
            grounded_context += prepared.turn.observations
            citations = list(dict.fromkeys(citations + prepared.turn.citations))

        grounded_context += self._chart_context(prepared.chart, prepared.chart_note)

        system_prompt = self._build_system_prompt(grounded_context, expertise_level, emotion_analysis)

        prepared.grounded_context = grounded_context
        prepared.citations = citations
        prepared.history = history
        prepared.has_grounding = bool(citations) or prepared.chart is not None
        prepared.llm_messages = _fit_prompt_budget(system_prompt, history, message)
        # The reader's own words count as evidence, and so do measurements an
        # earlier turn's tools made. The assistant's prose never does: a guess
        # made once must not become the evidence that excuses it next time.
        prepared.evidence = "\n".join(
            [
                grounded_context,
                message,
                *(prior.content if prior.role == "user" else prior.observations
                  for prior in stored_messages),
            ]
        )
        yield "Writing the answer"

    async def _narrate(self, prepared: PreparedTurn) -> str:
        """Word the answer in one piece, for the non-streaming endpoint."""
        if prepared.turn.answer and validate_response(prepared.turn.answer):
            # The planner already answered; a second model call would only repeat it.
            return prepared.turn.answer

        token = _CURRENT_EMOTION.set(prepared.emotion_analysis)
        try:
            content, grounded = await self._generate_reply(
                prepared.llm_messages, prepared.grounded_context, prepared.has_grounding
            )
        finally:
            _CURRENT_EMOTION.reset(token)
        prepared.has_grounding = grounded
        return content

    def _checked_reply(self, prepared: PreparedTurn, content: str) -> tuple[str, bool]:
        """Stage 7 on a whole reply: no redrawn chart, no invented score or row.

        Returns the text and whether anything invented had to be removed, which
        is what makes the reply ungrounded even after it has been cleaned.
        """
        if prepared.chart is not None:
            content, drawn = strip_ascii_chart(content)
            if drawn:
                logger.info("Removed %d text drawing(s) of the chart already on screen.", drawn)
        content, scaffolding = strip_tool_scaffolding(content)
        if scaffolding:
            logger.info("Removed %d piece(s) of copied tool scaffolding from the reply.", scaffolding)
        content, invented = self._without_invented_results(prepared, content)
        content, misnamed = self._with_real_artifact(prepared, content)
        if misnamed:
            logger.info("Corrected %d claim(s) about the file that was exported.", misnamed)
        content, removed = strip_performance_claims(content)
        if removed:
            content = f"{content}\n\n{NO_MODEL_NOTE}".strip()
            logger.info("Removed %d performance claim(s) from the reply.", removed)
        return content, bool(invented or removed or misnamed)

    def _with_real_artifact(self, prepared: PreparedTurn, text: str) -> tuple[str, int]:
        """The download on screen is the only file the answer may name."""
        attachment = prepared.turn.attachment
        if not attachment:
            return text, 0
        return correct_artifact_claims(
            text,
            str(attachment.get("filename") or ""),
            int(attachment.get("row_count") or 0),
            int(attachment.get("column_count") or 0),
        )

    def _without_invented_results(self, prepared: PreparedTurn, content: str) -> tuple[str, bool]:
        """A turn whose tool failed may not show results that tool never produced."""
        if not any(not result.ok for result in prepared.turn.results):
            return content, False
        if admits_simulation(content):
            logger.info("Replaced a reply that admitted simulating results with the tool failure.")
            return prepared.turn.failure_account(), True
        cleaned, dropped = strip_unsupported_figures(content, prepared.evidence)
        if dropped:
            logger.info("Removed %d piece(s) stating figures no tool measured.", dropped)
            return cleaned.strip() or prepared.turn.failure_account(), True
        return content, False

    async def _finalize(self, prepared: PreparedTurn, content: str) -> ChatMessage:
        """Stage 7: hold the reply to the evidence, then store it."""
        content, altered = self._checked_reply(prepared, content)
        verification = verify_answer(
            content, prepared.evidence, citation_count=prepared.knowledge_citations
        )
        grounded = prepared.has_grounding
        if altered or not verification.ok:
            grounded = False
        if not verification.ok:
            logger.info("Reply is not fully grounded: %s", verification.summary())

        measured = prepared.turn.observations
        if not measured and prepared.chart is not None:
            # A chart is a measurement too, so its values carry forward.
            measured = self._chart_context(prepared.chart, prepared.chart_note)

        assistant_message = ChatMessage(
            role="assistant",
            content=content,
            timestamp=datetime.now(timezone.utc),
            grounded=grounded,
            citations=prepared.citations,
            search_performed=prepared.turn.search_performed,
            chart=prepared.chart,
            chart_note=prepared.chart_note,
            attachment=(
                ChatAttachment(**prepared.turn.attachment)
                if prepared.turn.attachment else None
            ),
            observations=measured,
            suggestions=self._suggest_follow_ups(
                prepared.llm_messages[-1].content if prepared.llm_messages else "",
                content,
                prepared.grounded_context,
                prepared.chart,
            ),
        )

        await self.conversations.append_message(prepared.conversation_id, assistant_message)
        return assistant_message

    async def _stream_reply(self, prepared: PreparedTurn) -> AsyncIterator[str]:
        """Yield the answer sentence by sentence, checking each one as it completes.

        A sentence is the smallest unit the stage-7 rules can judge, so nothing
        is shown before it has been checked for a performance claim. When a tool
        failed this turn the whole reply is held instead, because a fabricated
        result table can only be recognised once the reply is complete.
        """
        planner_answer = prepared.turn.answer
        if planner_answer and validate_response(planner_answer):
            # The planner already answered; a second model call would only repeat
            # it. Its words are still checked before any of them are shown.
            tokens = _as_stream(planner_answer)
        else:
            try:
                provider = get_llm_provider()
            except LLMProviderError as exc:
                logger.warning("No LLM provider available: %s", exc)
                prepared.has_grounding = False
                yield self._offline_fallback(prepared.grounded_context)
                return

            tokens = provider.stream(LLMRequest(
                messages=prepared.llm_messages,
                model=settings.LLM_MODEL or None,
                temperature=self._temperature(prepared.emotion_analysis),
                max_tokens=getattr(settings, "OLLAMA_MAX_TOKENS", 768),
            ))

        buffer = ""
        emitted: list[str] = []
        removed = 0
        drawings = 0
        misnamed = 0
        hold = any(not result.ok for result in prepared.turn.results)
        failure: LLMProviderError | None = None
        try:
            async for token in tokens:
                buffer += token
                if hold:
                    continue
                sentences, buffer = split_complete_sentences(buffer)
                whole = "".join(sentences)
                if prepared.chart is not None:
                    if has_open_fence(whole):
                        # A text drawing of the chart can only be judged once its
                        # fence closes, so nothing inside it is shown yet.
                        buffer = whole + buffer
                        continue
                    whole, drawn = strip_ascii_chart(whole)
                    drawings += drawn
                    sentences, tail = split_complete_sentences(whole)
                    buffer = tail + buffer
                for sentence in sentences:
                    text, dropped = _without_performance_claim(sentence)
                    removed += dropped
                    text, _scaffolding = strip_tool_scaffolding(text)
                    text, wrong = self._with_real_artifact(prepared, text)
                    misnamed += wrong
                    if text:
                        emitted.append(text)
                        yield text
        except LLMProviderError as exc:
            logger.warning("LLM streaming failed: %s", exc)
            failure = exc
        except Exception as exc:  # unexpected provider bug must not break the stream
            logger.exception("Unexpected LLM failure: %s", exc)
            failure = LLMProviderError("The local language model stopped unexpectedly.")

        if failure is not None:
            prepared.has_grounding = False
            if emitted:
                yield f"\n\nThe answer stopped early: {failure}"
            else:
                yield f"{failure}\n\n{self._offline_fallback(prepared.grounded_context)}"
            return

        if hold:
            content, altered = self._checked_reply(prepared, buffer)
            if altered:
                prepared.has_grounding = False
            pieces, tail = split_complete_sentences(content)
            for piece in [*pieces, tail]:
                if piece:
                    emitted.append(piece)
                    yield piece
        else:
            if prepared.chart is not None:
                buffer, drawn = strip_ascii_chart(buffer)
                drawings += drawn
            buffer, _scaffolding = strip_tool_scaffolding(buffer)
            buffer, wrong = self._with_real_artifact(prepared, buffer)
            misnamed += wrong
            text, dropped = _without_performance_claim(buffer)
            removed += dropped
            if text:
                emitted.append(text)
                yield text
            if removed or misnamed:
                prepared.has_grounding = False
            if removed:
                yield f"\n\n{NO_MODEL_NOTE}"
            if drawings:
                logger.info("Removed %d text drawing(s) of the chart already on screen.", drawings)

        if not validate_response("".join(emitted)):
            prepared.has_grounding = False
            yield self._offline_fallback(prepared.grounded_context)

    @staticmethod
    def _suggest_follow_ups(
        user_message: str,
        reply: str,
        context: str,
        chart: ChartResult | None,
    ) -> list[str]:
        """Deterministic follow-up suggestions based on what just happened."""
        msg = user_message.lower()
        tips: list[str] = []

        # After a chart: offer related actions
        if chart is not None:
            tips.append("Show the data behind this chart")
            tips.append("Draw a different chart type")
            tips.append("Export this data as CSV")
            return tips[:4]

        # After a preview / profile / quality check
        if any(w in msg for w in ("preview", "first", "sample", "head")):
            tips.extend(["Profile my dataset", "Check data quality", "Recommend ML models"])
        elif any(w in msg for w in ("profile", "column", "how many")):
            tips.extend(["Check data quality", "Show feature distributions", "Recommend ML models"])
        elif any(w in msg for w in ("quality", "duplicate", "outlier", "missing")):
            tips.extend(["Show preprocessing steps", "Recommend ML models", "Export clean data as CSV"])
        elif any(w in msg for w in ("recommend", "model", "algorithm", "which")):
            tips.extend(["Explain the top recommendation", "Show a chart of the target column", "Check data quality"])
        elif any(w in msg for w in ("export", "download", "save")):
            tips.extend(["Preview first 5 rows", "Profile my dataset", "Draw a chart"])
        elif any(w in msg for w in ("max", "min", "mean", "average", "count", "sum", "value")):
            tips.extend(["Profile my dataset", "Show a chart of this column", "Check for outliers"])
        else:
            # General fallback
            tips.extend(["Preview first 5 rows", "Profile my dataset", "Recommend ML models"])

        return tips[:4]

    def _temperature(self, emotion_analysis=None) -> float:
        """Calmer wording for a frustrated reader, more exploratory for a curious one."""
        if emotion_analysis is None:
            return 0.3
        emotion = emotion_analysis.emotion.primary_emotion
        if emotion == "frustrated":
            return 0.2
        if emotion == "curious":
            return 0.5
        if emotion == "confused":
            return 0.25
        return 0.3

    @staticmethod
    def _asks_for_a_tool(message: str) -> bool:
        """An explicit export or query is work for the agent, never a chart edit.

        "Export only the rows where…" contains the word "only", which otherwise
        reads as an instruction about the chart already on screen.
        """
        return wants_an_export(message) or bool(sql_in(message))

    async def _chart_turn(
        self,
        *,
        project_id: str,
        user_id: str,
        message: str,
        dataset_id: str | None,
        chart_id: str | None,
        selection: ChartSelection | None,
        workspace_id: str | None,
        powerbi_dataset_id: str | None,
    ) -> tuple[ChartResult | None, str | None]:
        """Draw or change a chart when this turn is about one.

        Returns ``(chart, note)``. A failure is reported as a note rather than
        raised, because the reader still deserves an answer in plain words.
        """
        try:
            if selection and selection.point_ids:
                outcome = await self.charts.apply_selection(
                    user_id=user_id, selection=selection, message=message
                )
                return outcome.chart, " ".join(outcome.changes)
            if chart_id and looks_like_a_chart_edit(message) and not self._asks_for_a_tool(message):
                outcome = await self.charts.edit_with_message(
                    chart_id=chart_id, user_id=user_id, message=message
                )
                return outcome.chart, " ".join(outcome.changes)
            if wants_a_chart(message):
                chart = await self.charts.build_from_message(
                    project_id=project_id,
                    user_id=user_id,
                    message=message,
                    dataset_id=dataset_id,
                    workspace_id=workspace_id,
                    powerbi_dataset_id=powerbi_dataset_id,
                )
                return chart, None
        except DataMentorException as exc:
            logger.info("Chart turn did not produce a chart: %s", exc.detail)
            return None, exc.detail
        except Exception as exc:  # a chart bug must never take the chat down
            logger.exception("Unexpected chart failure: %s", exc)
            return None, "The chart could not be drawn because of an unexpected problem on the server."
        return None, None

    @staticmethod
    def _chart_context(chart: ChartResult | None, chart_note: str | None) -> str:
        if chart is not None:
            block = (
                "\n\nCHART DRAWN FROM REAL DATA FOR THIS TURN:\n"
                f"- {chart.understanding}\n"
                f"- {chart.explanation}\n"
                f"- Rows behind it: {chart.row_count}. Points drawn: {len(chart.points)}.\n"
            )
            # Naming every plotted value is what stops the model inventing figures
            # for the marks it was not told about.
            shown = ", ".join(f"{point.label} = {point.y}" for point in chart.points[:12])
            if shown:
                block += f"- Plotted values: {shown}.\n"
            total = sum(point.y for point in chart.points)
            if total > 0:
                # A share the model has to work out is a share it gets wrong, so
                # the arithmetic is done here and quoted like any other measurement.
                shares = ", ".join(
                    f"{point.label} = {point.y / total:.1%}" for point in chart.points[:12]
                )
                block += f"- Share of the plotted total ({total:g}): {shares}.\n"
            if len(chart.points) > 12:
                block += f"- Only the first 12 of {len(chart.points)} points are listed.\n"
            elif chart.points:
                block += f"- These {len(chart.points)} categories are all of them; there are no others.\n"
            if chart.dax:
                block += f"- The Power BI query used was:\n{chart.dax}\n"
            if chart_note:
                block += f"- What changed: {chart_note}\n"
            if chart.warning:
                block += f"- Warning shown to the user: {chart.warning}\n"
            return block + (
                "Describe in one or two plain sentences what the chart shows and what the reader "
                "can do next: mark points on the chart to hide them, or ask for another chart type. "
                "Only use numbers that appear above."
            )
        if chart_note:
            return (
                "\n\nTHE CHART THE READER ASKED FOR COULD NOT BE DRAWN:\n"
                f"- {chart_note}\n"
                "Say plainly what is missing and ask for it. Do not claim a chart was drawn."
            )
        return ""

    async def _generate_reply(
        self,
        llm_messages: list[LLMMessage],
        grounded_context: str,
        has_grounding: bool,
    ) -> tuple[str, bool]:
        """Call the configured LLM, falling back to guidance when unavailable.

        Returns ``(content, grounded)``. A provider failure must not break the
        chat endpoint, so any LLM error degrades to an actionable message.
        """
        try:
            provider = get_llm_provider()
        except LLMProviderError as exc:
            logger.warning("No LLM provider available: %s", exc)
            return self._offline_fallback(grounded_context), False

        # Adjust temperature based on emotional context
        # Lower temperature for frustrated users (more focused, reassuring responses)
        # Higher temperature for curious users (more creative, exploratory responses)
        request = LLMRequest(
            messages=llm_messages,
            model=settings.LLM_MODEL or None,
            temperature=self._temperature(_CURRENT_EMOTION.get()),
            max_tokens=getattr(settings, "OLLAMA_MAX_TOKENS", 768),
        )

        try:
            response = await provider.generate(request)
        except LLMProviderError as exc:
            logger.warning("LLM generation failed: %s", exc)
            return f"{exc}\n\n{self._offline_fallback(grounded_context)}", False
        except Exception as exc:  # unexpected provider bug must not 500 the chat
            logger.exception("Unexpected LLM failure: %s", exc)
            return self._offline_fallback(grounded_context), False

        if not validate_response(response.content):
            return self._offline_fallback(grounded_context), False

        # Only claim grounding when a completed analysis actually backed it.
        return response.content, has_grounding

    @staticmethod
    def _offline_fallback(grounded_context: str) -> str:
        """Deterministic reply used when the LLM cannot be reached."""
        if "Verified analysis results" in grounded_context:
            return (
                "The local language model is unavailable right now, so I cannot "
                "give a full explanation. Here is the analysis summary "
                f"instead:\n\n{grounded_context}\n\n"
                "Start Ollama ('ollama serve') to enable conversational answers."
            )
        return (
            "The local language model is unavailable right now. Start Ollama "
            "with 'ollama serve' and run an analysis for this project to enable "
            "conversational answers."
        )
