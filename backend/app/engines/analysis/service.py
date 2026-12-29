from __future__ import annotations
import logging
from typing import Callable

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.exceptions import NotFoundError
from app.db.repositories.dataset_repository import DatasetRepository
from app.db.repositories.profile_repository import ProfileRepository
from app.db.repositories.analysis_repository import AnalysisRepository, AnalysisResultModel
from app.engines.dataio import load_dataframe
from app.engines.profiling.service import ProfilingService
from app.engines.quality_fairness.service import QualityFairnessService
from app.engines.target_detection.service import TargetDetectionService
from app.engines.intent_parser.service import IntentParserService
from app.engines.problem_detection.service import ProblemDetectionService
from app.engines.preprocessing.service import PreprocessingService
from app.engines.preprocessing_preview.service import PreprocessingPreviewService
from app.engines.recommendation.service import RecommendationService
from app.engines.sensitivity.service import SensitivityService
from app.rag.okf_dataset_compiler import OKFDatasetCompiler

ENGINE_VERSION = "1.0.0"

logger = logging.getLogger(__name__)

ProgressFn = Callable[[int, str], None]


class DecisionAnalysisService:
    """Runs the full Phase 2 decision pipeline for one dataset.

    Order: profile (if missing) -> target detection -> quality & fairness ->
    intent -> problems -> preprocessing plan -> preview -> recommendation ->
    sensitivity. The pipeline stops at recommendation + explanation; it never
    trains models or reports performance metrics.
    """

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.datasets = DatasetRepository(db)
        self.profiles = ProfileRepository(db)
        self.analyses = AnalysisRepository(db)

    async def run(
        self,
        dataset_id: str,
        project_id: str,
        user_id: str,
        target_column: str | None = None,
        requirement: str = "",
        progress: ProgressFn | None = None,
    ) -> AnalysisResultModel:
        dataset = await self.datasets.get(dataset_id)
        if not dataset:
            raise NotFoundError("Dataset not found")

        try:
            result = await self._pipeline(dataset_id, project_id, user_id,
                                          target_column, requirement, progress)
        except Exception as e:
            await self.analyses.upsert_by_dataset(AnalysisResultModel(
                dataset_id=dataset_id, project_id=project_id, user_id=user_id,
                status="failed", target_column=target_column, requirement=requirement,
                error=f"Analysis could not be completed: {e}",
                engine_version=ENGINE_VERSION))
            await self.datasets.update(dataset_id, {"upload_status": "profiled"})
            raise

        await self.datasets.update(dataset_id, {"upload_status": "analyzed"})
        return result

    async def _pipeline(self, dataset_id, project_id, user_id,
                        target_column, requirement,
                        progress: ProgressFn | None = None) -> AnalysisResultModel:
        report: ProgressFn = progress or (lambda percent, message: None)

        report(10, "Loading dataset and profile...")
        dataset = await self.datasets.get(dataset_id)
        df = load_dataframe(dataset.storage_path, dataset.file_type,
                            getattr(dataset, "selected_sheet", None))

        profile = await self.profiles.find_by_dataset(dataset_id)
        if profile is None:
            profile = await ProfilingService(self.db).profile_dataset(dataset_id, df=df)

        report(30, "Detecting target and assessing quality & fairness...")
        target = TargetDetectionService().detect(profile)
        effective_target = target_column or target.suggested_target

        # Reuse the in-memory dataframe and profile instead of re-reading disk and DB.
        quality = QualityFairnessService(self.db).build_report(
            dataset_id, profile, df, effective_target
        )
        intent = IntentParserService().parse(
            requirement, effective_target, target.suggested_problem_type)

        report(50, "Identifying problems and building preprocessing plan...")
        problems = ProblemDetectionService().detect(quality, profile, intent)
        plan = PreprocessingService().recommend(profile, problems, intent)

        report(70, "Generating preprocessing preview...")
        preview = PreprocessingPreviewService().apply(df, plan)

        report(85, "Scoring algorithm recommendations...")
        recs = RecommendationService().recommend(intent, profile, quality, plan)
        baseline = recs.recommendations[0] if recs.recommendations else None

        report(95, "Running sensitivity analysis...")
        sensitivity = SensitivityService().analyze(
            intent, profile, quality, plan,
            baseline.algorithm_id if baseline else "",
            baseline.name if baseline else "") if baseline else None

        result = await self.analyses.upsert_by_dataset(AnalysisResultModel(
            dataset_id=dataset_id, project_id=project_id, user_id=user_id,
            status="completed", requirement=requirement,
            target_column=effective_target, problem_type=intent.problem_type,
            intent=intent,
            quality=quality.model_dump(by_alias=True, exclude={"id", "created_at", "updated_at"}),
            target_candidates=target.candidates,
            suggested_target=target.suggested_target,
            suggested_problem_type=target.suggested_problem_type,
            problems=problems,
            preprocessing_plan=plan,
            preprocessing_preview=preview,
            recommendations=recs.recommendations,
            sensitivity=sensitivity,
            engine_version=ENGINE_VERSION,
        ))

        self._compile_dossier(profile, result, dataset.original_filename)
        return result

    def _compile_dossier(self, profile, result: AnalysisResultModel, filename: str) -> None:
        """Ground the chatbot in this dataset's own results.

        A dossier is a retrieval convenience, not a pipeline output: if it cannot
        be written the analysis still stands.
        """
        try:
            OKFDatasetCompiler().compile(
                profile, result, project_id=result.project_id, filename=filename)
        except Exception as exc:
            logger.warning("Could not compile the dataset knowledge dossier: %s", exc)
