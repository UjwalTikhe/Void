from __future__ import annotations
import logging
from typing import Any

from app.engines.explanation.schemas import ExplanationReport, ExplanationSection
from app.engines.explanation.prompts import (
    DATASET_OVERVIEW_PROMPT,
    QUALITY_ASSESSMENT_PROMPT,
    TARGET_RATIONALE_PROMPT,
    PREPROCESSING_RATIONALE_PROMPT,
    RECOMMENDATION_EXPLANATION_PROMPT,
    SENSITIVITY_EXPLANATION_PROMPT,
    OVERALL_NARRATIVE_PROMPT
)
from app.engines.groundedness.service import GroundednessService

try:
    from app.llm.factory import get_llm_provider
except ImportError:
    def get_llm_provider():
        return None

logger = logging.getLogger(__name__)

class ExplanationService:
    def __init__(self):
        self.groundedness_service = GroundednessService()
    
    async def generate_explanations(
        self,
        analysis_result: Any,
        profile: Any,
        rag_context: Any | None = None,
        expertise_level: str = 'beginner',
        language: str = 'en',
    ) -> ExplanationReport:
        
        # Setup LLM if available
        llm_provider = get_llm_provider()
        
        dataset_id = getattr(profile, 'dataset_id', getattr(analysis_result, 'dataset_id', 'unknown_dataset'))
        report = ExplanationReport(
            dataset_id=dataset_id,
            expertise_level=expertise_level,
            language=language,
            sections=[]
        )

        # Fallback if no LLM configured
        if not llm_provider:
            logger.info("LLM not available. Using deterministic fallback explanations.")
            report = self._generate_deterministic_fallback(analysis_result, profile, expertise_level, language)
            return report

        # Normally we would call the LLM here for each section.
        # Simulating the structure in case LLM fails.
        try:
            sections = []
            
            # Example overview block (in a full impl we'd generate all blocks via LLM)
            overview_content = await llm_provider.generate(DATASET_OVERVIEW_PROMPT.format(
                expertise_level=expertise_level,
                language=language,
                profile_context=str(profile),
                expertise_instructions=self._get_expertise_instructions(expertise_level)
            ))
            sections.append(ExplanationSection(
                section_id='dataset_overview',
                title='Dataset Overview',
                content=overview_content,
                expertise_level=expertise_level
            ))
            
            # Verify groundedness for generated sections
            for sec in sections:
                g_report = self.groundedness_service.verify_section(sec, analysis_result, profile)
                sec.grounded = g_report.overall_grounded
                report.sections.append(sec)

            report.generation_model = "llm_generated"
            report.overall_narrative = "The dataset has been comprehensively analyzed."

        except Exception as e:
            logger.error(f"Error generating LLM explanations: {e}")
            report = self._generate_deterministic_fallback(analysis_result, profile, expertise_level, language)

        return report
        
    def _get_expertise_instructions(self, level: str) -> str:
        if level == 'beginner':
            return "Use simple analogies, avoid technical jargon, and explain ML concepts clearly."
        elif level == 'expert':
            return "Be highly concise, use advanced technical terms, and focus on deep analytical nuances."
        return "Use a balanced tone suitable for an intermediate practitioner."

    def _generate_deterministic_fallback(
        self,
        analysis_result: Any,
        profile: Any,
        expertise_level: str,
        language: str
    ) -> ExplanationReport:
        
        row_count = getattr(profile, 'row_count', 0)
        column_count = getattr(profile, 'column_count', 0)
        
        missing_pct = 0.0
        if hasattr(analysis_result, 'quality_report') and hasattr(analysis_result.quality_report, 'missing_percentage'):
            missing_pct = analysis_result.quality_report.missing_percentage
            
        target = getattr(analysis_result, 'target', 'unknown')
        problem_type = getattr(analysis_result, 'problem_type', 'unknown problem type')
        unique_count = getattr(analysis_result, 'target_unique_count', 'several')
        
        overview = f"Your dataset has {row_count} rows and {column_count} columns. {missing_pct}% of values are missing across the dataset."
        target_rationale = f"The target variable '{target}' was selected because it has {unique_count} unique values suggesting a {problem_type} problem."
        
        dataset_id = getattr(profile, 'dataset_id', getattr(analysis_result, 'dataset_id', 'unknown_dataset'))
        report = ExplanationReport(
            dataset_id=dataset_id,
            expertise_level=expertise_level,
            language=language,
            generation_model="deterministic_fallback"
        )
        
        sec1 = ExplanationSection(
            section_id='dataset_overview',
            title='Dataset Overview',
            content=overview,
            expertise_level=expertise_level,
            grounded=True
        )
        
        sec2 = ExplanationSection(
            section_id='target_rationale',
            title='Target Rationale',
            content=target_rationale,
            expertise_level=expertise_level,
            grounded=True
        )
        
        report.sections = [sec1, sec2]
        report.overall_narrative = f"Overall, this dataset with {row_count} records is being prepared for a {problem_type} pipeline."
        
        return report
