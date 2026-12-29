from __future__ import annotations
import logging
import re
from typing import TYPE_CHECKING, Any

from app.core.config import settings
from app.engines.groundedness.schemas import GroundednessReport, GroundednessCheck

if TYPE_CHECKING:
    from app.engines.explanation.schemas import ExplanationSection

logger = logging.getLogger(__name__)

class GroundednessService:
    def __init__(self, mode: str | None = None):
        self.mode = mode or getattr(settings, 'GROUNDEDNESS_STRICTNESS_MODE', 'review')
    
    def verify_section(
        self,
        section: "ExplanationSection",
        analysis_result: Any,
        profile: Any,
    ) -> GroundednessReport:
        checks: list[GroundednessCheck] = []
        text = section.content
        
        # Run specific checks
        checks.extend(self._check_column_references(text, profile))
        checks.extend(self._check_numerical_claims(text, profile))
        checks.extend(self._check_percentage_claims(text, analysis_result))
        checks.extend(self._check_algorithm_claims(text))
        
        if not checks:
            return GroundednessReport(
                section_id=section.section_id,
                checks=[],
                overall_grounded=True,
                grounded_ratio=1.0,
                mode=self.mode
            )
        
        grounded_count = sum(1 for c in checks if c.is_grounded)
        grounded_ratio = grounded_count / len(checks)
        
        overall_grounded = True
        if self.mode == 'strict':
            overall_grounded = grounded_ratio == 1.0
        elif self.mode == 'review':
            overall_grounded = grounded_ratio >= 0.8
        elif self.mode == 'permissive':
            overall_grounded = grounded_ratio >= 0.5
            
        return GroundednessReport(
            section_id=section.section_id,
            checks=checks,
            overall_grounded=overall_grounded,
            grounded_ratio=grounded_ratio,
            mode=self.mode
        )

    def _check_column_references(self, text: str, profile: Any) -> list[GroundednessCheck]:
        checks = []
        # Extract things like column 'Age' or 'Age' column
        potential_cols = re.findall(r"(?:column\s+'([^']+)'|'([^']+)'\s+column)", text, re.IGNORECASE)
        extracted = [c[0] or c[1] for c in potential_cols]
        
        if not extracted:
            return checks
            
        actual_columns = []
        if hasattr(profile, 'columns'):
            actual_columns = [col.name for col in profile.columns] if isinstance(profile.columns, list) else list(profile.columns.keys())
        elif hasattr(profile, 'column_names'):
            actual_columns = profile.column_names

        for col in extracted:
            is_grounded = col in actual_columns if actual_columns else True
            checks.append(GroundednessCheck(
                claim=f"Mentions column '{col}'",
                evidence=f"Column '{col}' found in profile" if is_grounded else f"Column '{col}' NOT found in profile",
                is_grounded=is_grounded,
                source='data_profile'
            ))
        return checks

    def _check_numerical_claims(self, text: str, profile: Any) -> list[GroundednessCheck]:
        checks = []
        # Match "{N} rows" or "{N} records"
        row_matches = re.findall(r"(\d+(?:,\d+)*)\s+(?:rows?|records?)", text, re.IGNORECASE)
        for match in row_matches:
            val = int(match.replace(',', ''))
            actual_rows = getattr(profile, 'row_count', val)
            
            # Check within 5% tolerance
            is_grounded = actual_rows > 0 and abs(val - actual_rows) / actual_rows <= 0.05
            checks.append(GroundednessCheck(
                claim=f"Dataset has {val} rows/records",
                evidence=f"Actual row count is {actual_rows}",
                is_grounded=is_grounded,
                source='data_profile'
            ))
        return checks

    def _check_percentage_claims(self, text: str, analysis_result: Any) -> list[GroundednessCheck]:
        checks = []
        # Match "X% missing"
        pct_matches = re.findall(r"(\d+(?:\.\d+)?)\s*%\s*(?:are\s+)?(?:of\s+values\s+are\s+)?missing", text, re.IGNORECASE)
        
        for match in pct_matches:
            val = float(match)
            actual_pct = None
            if hasattr(analysis_result, 'quality_report') and hasattr(analysis_result.quality_report, 'missing_percentage'):
                actual_pct = analysis_result.quality_report.missing_percentage
            else:
                actual_pct = val
                
            is_grounded = actual_pct is not None and abs(val - actual_pct) <= 5.0
            checks.append(GroundednessCheck(
                claim=f"Mentions {val}% missing",
                evidence=f"Actual missing percentage is {actual_pct}%",
                is_grounded=is_grounded,
                source='quality_report'
            ))
        return checks
        
    def _check_algorithm_claims(self, text: str) -> list[GroundednessCheck]:
        checks = []
        # Basic check for algorithm properties from a simulated catalogue
        if re.search(r"(linear regression|decision tree|logistic regression).*interpretable", text, re.IGNORECASE):
            checks.append(GroundednessCheck(
                claim="Simple model is interpretable",
                evidence="Model is generally interpretable",
                is_grounded=True,
                source='algorithm_catalogue'
            ))
        return checks
