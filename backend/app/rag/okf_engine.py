from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any
import yaml

from app.core.text import normalise
from app.rag.schemas import RAGChunk
from app.rag.okf_schemas import (
    OKFConcept,
    OKFException,
    OKFFusedDocument,
    OKFFusionReport,
    OKFSource,
)

logger = logging.getLogger(__name__)

_LINK_STOPWORDS = frozenset({
    "and", "the", "for", "with", "when", "that", "this", "from", "into", "your",
    "data", "dataset", "standard", "rule", "rules", "guideline", "guidance",
    "algorithm", "algorithms", "value", "values", "model", "models", "using",
})

_SEVERITY_RANK = {"critical": 0, "warning": 1, "info": 2}
_TREE_MODEL_TERMS = (
    "decision tree", "random forest", "gradient boost", "xgboost", "lightgbm", "catboost",
)
_ORDINAL_TRAP_TERMS = (
    "label encoder", "label encoding", "labelencod", "ordinal encoding",
    "arbitrary integer", "integer code", "integer cod",
)


def _k_or(*values: str) -> str:
    """Kleene three-valued OR over {'true', 'false', 'unknown'}."""
    if "true" in values:
        return "true"
    if values and all(v == "false" for v in values):
        return "false"
    return "unknown"


def _k_and(*values: str) -> str:
    """Kleene three-valued AND over {'true', 'false', 'unknown'}."""
    if "false" in values:
        return "false"
    if values and all(v == "true" for v in values):
        return "true"
    return "unknown"


def _opt_bool(ctx: dict[str, Any], key: str) -> str:
    if key not in ctx or ctx[key] is None:
        return "unknown"
    return "true" if bool(ctx[key]) else "false"


def _opt_float(ctx: dict[str, Any], key: str) -> float | None:
    if key not in ctx or ctx[key] is None:
        return None
    try:
        return float(ctx[key])
    except (TypeError, ValueError):
        return None


def _opt_int(ctx: dict[str, Any], key: str) -> int | None:
    if key not in ctx or ctx[key] is None:
        return None
    try:
        return int(ctx[key])
    except (TypeError, ValueError):
        return None


def parse_frontmatter_markdown(content: str) -> tuple[dict[str, Any], str]:
    """Parse YAML frontmatter and markdown body from string."""
    pattern = r"^---\s*\n(.*?)\n---\s*\n(.*)$"
    match = re.match(pattern, content, re.DOTALL)
    if not match:
        return {}, content.strip()

    yaml_block, body = match.groups()
    try:
        metadata = yaml.safe_load(yaml_block) or {}
    except Exception as e:
        logger.warning(f"Failed to parse YAML frontmatter: {e}")
        metadata = {}

    return metadata, body.strip()


class OKFFusionEngine:
    """Open Knowledge Format (OKF v0.2) Fusion & Synthesis Engine.
    
    Solves the cross-page exception disconnect in traditional RAG by explicitly
    linking primary rules with distant exceptions (e.g. Page 2 ↔ Page 5) and
    compiling unified, exception-aware Fused Knowledge Documents ('Document X').
    """

    def __init__(self, bundle_dir: Path | str | None = None):
        if bundle_dir:
            self.bundle_dir = Path(bundle_dir)
        else:
            base_dir = Path(__file__).resolve().parent.parent.parent
            self.bundle_dir = base_dir / "knowledge" / "okf_bundle"

        self.concepts: dict[str, OKFConcept] = {}
        self.fused_documents: dict[str, OKFFusedDocument] = {}
        self._keywords: dict[str, set[str]] = {}
        self._keyword_owners: dict[str, int] = {}

    def load_bundle(self) -> dict[str, OKFConcept]:
        """Traverse the bundle directory and parse all OKF markdown concepts."""
        self.concepts.clear()
        if not self.bundle_dir.exists():
            logger.warning(f"OKF bundle directory not found at {self.bundle_dir}")
            return self.concepts

        for md_path in self.bundle_dir.glob("**/*.md"):
            if md_path.name in ("index.md", "log.md"):
                continue

            try:
                text = md_path.read_text(encoding="utf-8")
                metadata, body = parse_frontmatter_markdown(text)
                if not metadata and not body:
                    continue

                concept_id = metadata.get("id") or md_path.stem
                concept_type = metadata.get("type", "Data Science Concept")
                title = metadata.get("title", concept_id.replace("_", " ").title())
                description = metadata.get("description", "")
                tags = metadata.get("tags", [])
                applies_to = metadata.get("applies_to", [])
                prerequisites = metadata.get("prerequisites", [])
                trust_tier = metadata.get("trust_tier", "human-reviewed")

                # Parse sources
                raw_sources = metadata.get("sources", [])
                sources = []
                for s in raw_sources:
                    if isinstance(s, dict):
                        sources.append(OKFSource(
                            resource=s.get("resource", "document.pdf"),
                            page=s.get("page"),
                            title=s.get("title"),
                            author=s.get("author"),
                            last_modified=s.get("last_modified"),
                        ))
                    elif isinstance(s, str):
                        sources.append(OKFSource(resource=s))

                # Parse exceptions
                raw_exceptions = metadata.get("exceptions", [])
                exceptions = []
                for exc in raw_exceptions:
                    if isinstance(exc, dict):
                        exc_source = None
                        if "source" in exc:
                            s = exc["source"]
                            if isinstance(s, dict):
                                exc_source = OKFSource(
                                    resource=s.get("resource", "document.pdf"),
                                    page=s.get("page"),
                                    title=s.get("title"),
                                )
                        exceptions.append(OKFException(
                            id=exc.get("id", f"{concept_id}_exc_{len(exceptions)}"),
                            title=exc.get("title", "Condition Exception"),
                            condition=exc.get("condition", "Not specified"),
                            override_action=exc.get("override_action", "Consult domain expert"),
                            severity=exc.get("severity", "critical"),
                            source=exc_source,
                            metadata=exc.get("metadata", {}),
                        ))

                concept = OKFConcept(
                    id=concept_id,
                    type=concept_type,
                    title=title,
                    description=description,
                    tags=tags,
                    sources=sources,
                    applies_to=applies_to,
                    exceptions=exceptions,
                    prerequisites=prerequisites,
                    body=body,
                    trust_tier=trust_tier,
                    metadata=metadata,
                )
                self.concepts[concept_id] = concept
            except Exception as e:
                logger.error(f"Failed to parse OKF concept file {md_path}: {e}")

        logger.info(f"Loaded {len(self.concepts)} OKF concepts from {self.bundle_dir}")
        return self.concepts

    def fuse_knowledge(self) -> dict[str, OKFFusedDocument]:
        """Synthesize unified Fused Knowledge Documents ('Document X') combining rules & distant exceptions."""
        if not self.concepts:
            self.load_bundle()

        self.fused_documents.clear()
        self._keywords.clear()
        self._keyword_owners.clear()

        for concept_id, concept in self.concepts.items():
            if concept.type.lower() == "exception":
                # Standalone exception concepts are fused into their parent rules
                continue

            # Gather base sources
            base_sources = list(concept.sources)
            base_citations = [s.display_citation() for s in base_sources] or ["Primary Knowledge Repository"]

            # Gather exceptions
            all_exceptions: list[OKFException] = list(concept.exceptions)
            exception_sources: list[OKFSource] = []

            # Check for linked exception concepts
            for other_id, other in self.concepts.items():
                if other.type.lower() == "exception" and other.metadata.get("parent_rule") == concept_id:
                    for exc in other.exceptions:
                        all_exceptions.append(exc)
                        if exc.source:
                            exception_sources.append(exc.source)
                    if other.sources:
                        exception_sources.extend(other.sources)

            for exc in all_exceptions:
                if exc.source and exc.source not in exception_sources:
                    exception_sources.append(exc.source)

            # One document holds the rule and every exception that qualifies it,
            # so retrieval cannot return the advice without its contraindication.
            content_blocks = [
                f"# {concept.title}",
                f"Kind: {concept.type}. Trust: {concept.trust_tier}.",
                f"Applies to: {', '.join(concept.applies_to) if concept.applies_to else 'general analysis'}",
                "",
                "## Guidance",
                concept.body,
                f"Source: {', '.join(base_citations)}",
                "",
            ]

            if all_exceptions:
                content_blocks.extend([
                    "## Exceptions that override this guidance",
                    "Check each condition below before applying the guidance above.",
                    "",
                ])
                for idx, exc in enumerate(all_exceptions, 1):
                    exc_cite = exc.source.display_citation() if exc.source else "Linked exception corpus"
                    content_blocks.extend([
                        f"### {idx}. {exc.title} ({exc.severity})",
                        f"- When this applies: {exc.condition}",
                        f"- What to do instead: {exc.override_action}",
                        f"- Source: {exc_cite}",
                        "",
                    ])
            else:
                content_blocks.extend([
                    "## Exceptions",
                    "No exceptions are catalogued for this guidance.",
                    "",
                ])

            if concept.prerequisites:
                content_blocks.extend([
                    "## Checks before you start",
                    *[f"- {req}" for req in concept.prerequisites],
                    "",
                ])

            fused_markdown = "\n".join(content_blocks)

            fused_doc = OKFFusedDocument(
                id=f"fused_{concept_id}",
                concept_id=concept_id,
                title=concept.title,
                rule_summary=concept.description or concept.title,
                fused_content=fused_markdown,
                base_sources=base_sources,
                exception_sources=exception_sources,
                exceptions=all_exceptions,
                has_exceptions=len(all_exceptions) > 0,
                metadata={
                    "concept_id": concept_id,
                    "tags": concept.tags,
                    "applies_to": concept.applies_to,
                    "exceptions_count": len(all_exceptions),
                },
            )
            self.fused_documents[fused_doc.id] = fused_doc
            self._keywords[concept_id] = {
                word
                for word in normalise(
                    " ".join([concept.title, *concept.tags, *concept.applies_to])
                ).split()
                if len(word) > 3 and word not in _LINK_STOPWORDS
            }

        for keywords in self._keywords.values():
            for word in keywords:
                self._keyword_owners[word] = self._keyword_owners.get(word, 0) + 1

        logger.info(f"Synthesized {len(self.fused_documents)} Fused Knowledge Documents.")
        return self.fused_documents

    def fused_for(self, chunk: RAGChunk, limit: int = 2) -> list[OKFFusedDocument]:
        """Fused documents whose rule this chunk talks about.

        A catalogue entry or handbook section retrieved on its own would carry
        the advice without the exception that lives on another page. Two shared
        keywords are required, and one of them must belong to this rule alone:
        "regression" is shared by every regressor, so it cannot identify one.
        """
        if not self.fused_documents:
            self.fuse_knowledge()

        text = normalise(
            " ".join([
                str(chunk.metadata.get("title", "")),
                str(chunk.metadata.get("section", "")),
                chunk.content[:400],
            ])
        )
        words = set(text.split())

        matches: list[tuple[int, str, OKFFusedDocument]] = []
        for concept_id, keywords in self._keywords.items():
            shared = keywords & words
            if len(shared) < 2:
                continue
            if not any(self._keyword_owners.get(word, 0) == 1 for word in shared):
                continue
            document = self.fused_documents.get(f"fused_{concept_id}")
            if document is not None:
                matches.append((len(shared), concept_id, document))

        matches.sort(key=lambda item: (-item[0], item[1]))
        return [document for _, _, document in matches[:limit]]

    def to_rag_chunks(self) -> list[RAGChunk]:
        """Convert all Fused Documents into searchable RAGChunk objects."""
        if not self.fused_documents:
            self.fuse_knowledge()

        chunks: list[RAGChunk] = []
        for fused_id, fused_doc in self.fused_documents.items():
            base_pages = [s.page for s in fused_doc.base_sources if s.page is not None]
            exc_pages = [s.page for s in fused_doc.exception_sources if s.page is not None]

            metadata = {
                "okf_fused": True,
                "concept_id": fused_doc.concept_id,
                "title": fused_doc.title,
                "has_exceptions": fused_doc.has_exceptions,
                "exceptions_count": len(fused_doc.exceptions),
                "base_pages": base_pages,
                "exception_pages": exc_pages,
                "base_sources": [s.display_citation() for s in fused_doc.base_sources],
                "exception_sources": [s.display_citation() for s in fused_doc.exception_sources],
                "exception_conditions": [e.condition for e in fused_doc.exceptions],
                "severity": [e.severity for e in fused_doc.exceptions],
            }

            chunks.append(RAGChunk(
                id=fused_id,
                content=fused_doc.fused_content,
                source="okf_fused_bundle",
                metadata=metadata,
                score=0.0,
            ))

        return chunks

    def _missingness_value(self, dataset_context: dict[str, Any]) -> float | None:
        vals = [
            v for v in (
                _opt_float(dataset_context, "missing_percentage"),
                _opt_float(dataset_context, "max_column_missing_percentage"),
            )
            if v is not None
        ]
        return max(vals) if vals else None

    def evaluate_exception_status(
        self,
        exc: OKFException,
        dataset_context: dict[str, Any],
    ) -> tuple[str, str]:
        """Evaluate one exception under three-valued logic: 'true' | 'false' | 'unknown'.

        Missing context keys stay 'unknown' instead of silently coercing to 0/False.
        Independent OR/AND clauses are evaluated with Kleene logic (no short-circuiting).
        """
        exc_id = exc.id.lower()
        cond_lower = exc.condition.lower()
        query_lower = str(dataset_context.get("query") or "").lower()
        recommended_lower = " ".join(str(r).lower() for r in (dataset_context.get("recommended") or []))
        problem_type = str(dataset_context.get("problem_type") or "").lower()
        is_non_classification = problem_type in ("regression", "clustering", "unsupervised")

        max_miss = self._missingness_value(dataset_context)
        dup_pct = _opt_float(dataset_context, "duplicate_percentage")
        row_count = _opt_int(dataset_context, "row_count")
        feature_count = _opt_int(dataset_context, "feature_count")
        max_cat = _opt_int(dataset_context, "max_category_count")
        max_skew = _opt_float(dataset_context, "max_abs_skewness")
        target_skew = _opt_float(dataset_context, "target_skewness")
        max_out = _opt_float(dataset_context, "max_outlier_percentage")
        max_corr = _opt_float(dataset_context, "max_abs_correlation")

        skew_status = (
            ("true" if max_skew > 1.5 else "false")
            if max_skew is not None
            else _opt_bool(dataset_context, "has_high_skewness")
        )
        outlier_status = (
            ("true" if max_out >= 5.0 else "false")
            if max_out is not None
            else _opt_bool(dataset_context, "has_outliers")
        )
        collinear_status = (
            ("true" if max_corr >= 0.90 else "false")
            if max_corr is not None
            else _opt_bool(dataset_context, "has_multicollinearity")
        )
        imbal_status = (
            "false" if is_non_classification else _opt_bool(dataset_context, "has_class_imbalance")
        )
        hc_flag = _opt_bool(dataset_context, "has_high_cardinality")
        dt_status = _opt_bool(dataset_context, "has_datetime")
        text_status = _opt_bool(dataset_context, "has_text")

        if exc_id == "exc_mnar_and_high_missingness":
            mnar = _opt_bool(dataset_context, "mnar_confirmed")
            if mnar == "true":
                return "true", "Values are confirmed Missing Not at Random (MNAR)"
            if max_miss is not None and max_miss >= 20.0:
                return "true", f"Dataset/column missingness is {max_miss:.1f}% (exceeds review threshold >= 20.0%)"
            if mnar == "false" and max_miss is not None:
                return "false", f"Missingness is {max_miss:.1f}% (< 20.0%) and MNAR is ruled out"
            return "unknown", "Missingness < 20.0% or unavailable, and MNAR mechanism cannot be determined from counts alone"

        if exc_id == "exc_missingness_skew_fairness":
            if max_miss is None:
                return "unknown", "Missingness percentage not provided"
            if max_miss < 20.0:
                return "false", f"Max missingness is {max_miss:.1f}% (< 20.0%)"
            if "sensitive_attributes" in dataset_context:
                has_sens = "true" if bool(dataset_context.get("sensitive_attributes")) else "false"
            else:
                has_sens = _opt_bool(dataset_context, "has_sensitive_attributes")
            if has_sens == "true":
                return "true", f"High missingness ({max_miss:.1f}%) with sensitive demographic attributes present"
            if has_sens == "false":
                return "false", "High missingness present, but no sensitive demographic attributes flagged"
            return "unknown", f"High missingness ({max_miss:.1f}%), but sensitive attribute status is unknown"

        if exc_id == "exc_tree_models_no_scaling":
            combined = f"{recommended_lower} {query_lower}".strip()
            if not combined:
                return "unknown", "No selected/recommended model or query mentions model family"
            if any(term in combined for term in _TREE_MODEL_TERMS):
                return "true", "Tree-based model (Decision Tree, Random Forest, or Boosting) is recommended or queried"
            return "false", "No tree-based model is recommended or queried"

        if exc_id == "exc_outliers_break_standard_scaler":
            status = _k_or(outlier_status, skew_status)
            if status == "true":
                reasons = []
                if outlier_status == "true":
                    reasons.append("severe outliers detected")
                if skew_status == "true":
                    reasons.append("extreme feature skewness detected")
                return "true", "; ".join(reasons).capitalize()
            if status == "false":
                return "false", "Neither severe outliers nor extreme skewness observed"
            return "unknown", "Outlier and/or skewness statistics unavailable"

        if exc_id == "exc_high_cardinality_onehot":
            cat_status = ("true" if max_cat > 50 else "false") if max_cat is not None else "unknown"
            status = _k_or(cat_status, hc_flag)
            if status == "true":
                detail = f" ({max_cat} unique categories > 50)" if max_cat is not None and max_cat > 50 else ""
                return "true", f"Dataset contains high-cardinality categorical variables{detail}"
            if status == "false":
                return "false", "No categorical column exceeds 50 unique categories"
            return "unknown", "Categorical cardinality statistics unavailable"

        if exc_id == "exc_ordinal_trap_nominal":
            flag = _opt_bool(dataset_context, "nominal_integer_encoded")
            if flag == "true":
                return "true", "Nominal categorical feature is integer-encoded without intrinsic order"
            if any(term in query_lower for term in _ORDINAL_TRAP_TERMS):
                return "true", "Query proposes or asks about integer/label/ordinal encoding for categoricals"
            if flag == "false":
                return "false", "No arbitrary integer encoding applied to nominal attributes"
            return "unknown", "Whether nominal features are integer-encoded is unspecified"

        if exc_id == "exc_smote_leakage_and_boundary_overlap":
            pre_split = _opt_bool(dataset_context, "smote_before_split")
            if pre_split == "true" or (
                "smote" in query_lower
                and any(p in query_lower for p in ("before split", "pre-split", "before train", "entire dataset", "prior to split"))
            ):
                return "true", "SMOTE proposed or applied prior to train/test split (leakage risk)"
            if imbal_status == "false":
                return "false", "No class imbalance observed, so SMOTE oversampling does not apply"
            overlap = _k_and(outlier_status, imbal_status)
            if overlap == "true":
                return "true", "Imbalanced dataset also exhibits heavy outliers (SMOTE boundary-overlap risk)"
            if pre_split == "false" and overlap == "false":
                return "false", "SMOTE restricted to post-split and no heavy outlier overlap"
            return "unknown", "SMOTE placement and class-overlap status are not fully determined"

        if exc_id == "exc_skewed_rare_events_do_not_clip":
            rare = _opt_bool(dataset_context, "rare_event_domain")
            status = _k_or(skew_status, rare)
            if status == "true":
                if rare == "true":
                    return "true", "Extreme values reflect rare high-value/fraud/failure events"
                return "true", "Numeric features or target exhibit severe skewness (|skew| > 1.5)"
            if status == "false":
                return "false", "No severe skewness and not marked as rare-event domain"
            return "unknown", "Skewness is moderate/missing and rare-event domain intent is unknown"

        if exc_id == "exc_skewed_and_multicollinear":
            t_skew = (
                ("true" if target_skew > 1.5 else "false")
                if target_skew is not None
                else skew_status
            )
            zero_inf = _opt_bool(dataset_context, "target_zero_inflation")
            status = _k_or(t_skew, zero_inf, collinear_status)
            if status == "true":
                reasons = []
                if t_skew == "true":
                    reasons.append("severe skewness (> 1.5)")
                if zero_inf == "true":
                    reasons.append("target zero-inflation")
                if collinear_status == "true":
                    corr_note = f" (max |r|={max_corr:.3f})" if max_corr is not None else ""
                    reasons.append(f"high multicollinearity{corr_note}")
                return "true", "OLS violation: " + "; ".join(reasons)
            if status == "false":
                return "false", "No severe skewness, zero-inflation, or multicollinearity >= 0.90"
            return "unknown", "Target skewness, zero-inflation, or correlation matrix unavailable"

        if exc_id == "exc_imbalanced_logistic":
            if imbal_status == "true":
                return "true", "Classification target exhibits severe class imbalance"
            if imbal_status == "false":
                return "false", "Task is non-classification or target is not severely imbalanced"
            return "unknown", "Class balance information unavailable"

        if exc_id == "exc_small_row_regularization":
            small_n = (
                ("true" if 0 < row_count < 200 else ("false" if row_count >= 200 else "unknown"))
                if row_count is not None
                else "unknown"
            )
            high_p_n = (
                ("true" if (feature_count / row_count) >= 0.2 else "false")
                if (row_count is not None and row_count > 0 and feature_count is not None and feature_count > 0)
                else "unknown"
            )
            status = _k_or(small_n, high_p_n)
            if status == "true":
                if small_n == "true":
                    return "true", f"Sample size is very small ({row_count} rows < 200)"
                return "true", f"High feature-to-row ratio ({feature_count}/{row_count} = {feature_count / row_count:.2f})"
            if status == "false":
                return "false", f"Sample size ({row_count} rows) and feature-to-row ratio are adequate"
            return "unknown", "Row or feature count unavailable"

        if exc_id == "exc_high_cardinality_rf":
            if max_cat is not None:
                if max_cat > 30:
                    return "true", f"Categorical column has {max_cat} unique categories (> 30)"
                return "false", f"Maximum unique categories is {max_cat} (<= 30)"
            if hc_flag in ("true", "false"):
                return hc_flag, (
                    "High-cardinality categorical column detected"
                    if hc_flag == "true"
                    else "No high-cardinality categorical column detected"
                )
            return "unknown", "Cardinality statistics unavailable"

        if exc_id == "exc_imbalance_rf":
            if imbal_status == "true":
                return "true", "Classification target exhibits severe class imbalance"
            if imbal_status == "false":
                return "false", "Task is non-classification or target is not severely imbalanced"
            return "unknown", "Class balance information unavailable"

        if exc_id == "exc_high_cardinality_and_imbalance":
            cat_30 = ("true" if max_cat > 30 else "false") if max_cat is not None else "unknown"
            status = _k_or(cat_30, hc_flag, imbal_status)
            if status == "true":
                reasons = []
                if cat_30 == "true":
                    reasons.append(f"categorical column has {max_cat} unique categories (> 30)")
                elif hc_flag == "true":
                    reasons.append("high-cardinality categorical column detected")
                if imbal_status == "true":
                    reasons.append("severe class imbalance detected")
                return "true", "; ".join(reasons).capitalize()
            if status == "false":
                return "false", "No categorical column > 30 unique and no severe class imbalance"
            return "unknown", "Cardinality and/or class balance statistics unavailable"

        if exc_id == "exc_small_dataset_boosting":
            if row_count is None or row_count <= 0:
                return "unknown", "Row count unavailable"
            if row_count < 200:
                return "true", f"Sample size is very small ({row_count} rows < 200)"
            return "false", f"Sample size is {row_count} rows (>= 200)"

        if exc_id == "exc_imbalance_boosting":
            if imbal_status == "true":
                return "true", "Classification target exhibits severe class imbalance"
            if imbal_status == "false":
                return "false", "Task is non-classification or target is not severely imbalanced"
            return "unknown", "Class balance information unavailable"

        if exc_id == "exc_skew_outliers_kmeans":
            status = _k_or(skew_status, outlier_status)
            if status == "true":
                reasons = []
                if skew_status == "true":
                    reasons.append("severe skewness")
                if outlier_status == "true":
                    reasons.append("heavy outliers")
                return "true", "K-Means centroid distortion risk: " + " and ".join(reasons)
            if status == "false":
                return "false", "No severe skewness or heavy outliers detected"
            return "unknown", "Skewness and/or outlier statistics unavailable"

        if exc_id == "exc_temporal_leakage_split":
            if dt_status == "true":
                return "true", "Dataset has datetime columns, so row order carries information"
            if dt_status == "false":
                return "false", "No datetime columns detected"
            return "unknown", "Datetime column status unavailable"

        if exc_id == "exc_duplicate_leakage":
            if dup_pct is None:
                return "unknown", "Duplicate percentage unavailable"
            if dup_pct > 5.0:
                return "true", f"{dup_pct:.1f}% of rows are exact duplicates (> 5.0%)"
            return "false", f"{dup_pct:.1f}% duplicate rows (<= 5.0%)"

        if exc_id == "exc_imbalance_accuracy_paradox":
            if imbal_status == "true":
                return "true", "Dataset exhibits severe minority class imbalance (accuracy paradox risk)"
            if imbal_status == "false":
                return "false", "Task is non-classification or target is not severely imbalanced"
            return "unknown", "Class balance information unavailable"

        # Fallback for custom/synthetic exception definitions outside the 18 OKF bundle rules
        if "missing" in cond_lower and ("40%" in cond_lower or "> 30" in cond_lower or "> 20" in cond_lower):
            if max_miss is None:
                return "unknown", "Missingness unavailable"
            return (
                ("true", f"Dataset missingness is {max_miss:.1f}% (exceeds review threshold)")
                if max_miss >= 20.0
                else ("false", f"Dataset missingness is {max_miss:.1f}% (< 20.0%)")
            )
        if "cardinality" in cond_lower:
            return hc_flag, "Dataset contains high-cardinality categorical variables" if hc_flag == "true" else "No high cardinality"
        if "skew" in cond_lower:
            return skew_status, "Target / numeric features exhibit severe skewness" if skew_status == "true" else "No severe skewness"
        if "imbalan" in cond_lower:
            return imbal_status, "Dataset exhibits severe minority class imbalance" if imbal_status == "true" else "No severe imbalance"
        if "duplicate" in cond_lower:
            if dup_pct is None:
                return "unknown", "Duplicate percentage unavailable"
            return ("true", f"{dup_pct:.1f}% of rows are duplicates") if dup_pct > 5.0 else ("false", f"{dup_pct:.1f}% duplicates")
        if "small" in cond_lower or "row" in cond_lower:
            if row_count is None or row_count <= 0:
                return "unknown", "Row count unavailable"
            return ("true", f"Sample size is very small ({row_count} rows)") if row_count < 200 else ("false", f"{row_count} rows")
        if any(word in cond_lower for word in ("time", "temporal", "series", "seasonal")):
            return dt_status, "Dataset has datetime columns, so row order carries information" if dt_status == "true" else "No datetime columns"
        if any(word in cond_lower for word in ("text", "token", "language")):
            return text_status, "Dataset has free-text columns" if text_status == "true" else "No text columns"
        return "unknown", f"No automated evaluator matched condition: {exc.condition}"

    def evaluate_exceptions_detailed(
        self,
        fused_doc: OKFFusedDocument,
        dataset_context: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Evaluate every exception in a fused document under three-valued logic, sorted by severity."""
        results: list[dict[str, Any]] = []
        for exc in fused_doc.exceptions:
            status, reason = self.evaluate_exception_status(exc, dataset_context)
            results.append({
                "exception_id": exc.id,
                "title": exc.title,
                "severity": exc.severity,
                "status": status,
                "trigger_reason": reason,
                "override_action": exc.override_action,
                "source": exc.source.display_citation() if exc.source else "OKF exception layer",
            })
        results.sort(key=lambda item: (_SEVERITY_RANK.get(item["severity"], 3), item["exception_id"]))
        return results

    def evaluate_active_exceptions(
        self,
        fused_doc: OKFFusedDocument,
        dataset_context: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Evaluate dataset metrics against exception trigger conditions.

        Backward-compatible wrapper returning only exceptions whose three-valued
        applicability status is 'true'.
        """
        return [
            {k: v for k, v in item.items() if k != "status"}
            for item in self.evaluate_exceptions_detailed(fused_doc, dataset_context)
            if item["status"] == "true"
        ]

    def expand_linked_exceptions(
        self,
        chunks: list[RAGChunk],
        dataset_context: dict[str, Any],
        *,
        max_depth: int = 1,
        compact_banners: bool = False,
    ) -> tuple[list[RAGChunk], list[dict[str, Any]], list[dict[str, Any]]]:
        """Post-reranking linked exception expansion (depth-bounded).

        Inspects the top-ranked chunks, links matching OKF fused documents,
        evaluates three-valued applicability ('true' / 'false' / 'unknown'),
        prepends triggered exception banners sorted by severity, and returns
        (expanded_chunks, triggered_violations, unknown_conditions).
        """
        if not self.fused_documents:
            self.fuse_knowledge()

        expanded: list[RAGChunk] = []
        seen_docs: set[str] = set()
        seen_true: set[str] = set()
        seen_unknown: set[str] = set()
        all_triggered: list[dict[str, Any]] = []
        all_unknown: list[dict[str, Any]] = []

        # Depth >= 1 also checks globally triggered critical exceptions whose rule docs link to the task
        for chunk in chunks:
            updated = chunk.model_copy()
            metadata = dict(updated.metadata)
            if chunk.source == "okf_fused_bundle":
                doc = self.fused_documents.get(chunk.id)
                docs = [doc] if doc is not None else []
            else:
                docs = [d for d in self.fused_for(chunk) if d.id not in seen_docs]

            chunk_true: list[dict[str, Any]] = []
            chunk_unknown: list[dict[str, Any]] = []
            for doc in docs:
                if max_depth < 1:
                    break
                seen_docs.add(doc.id)
                for item in self.evaluate_exceptions_detailed(doc, dataset_context):
                    if item["status"] == "true" and item["exception_id"] not in seen_true:
                        seen_true.add(item["exception_id"])
                        clean_item = {k: v for k, v in item.items() if k != "status"}
                        chunk_true.append(clean_item)
                        all_triggered.append(clean_item)
                    elif item["status"] == "unknown" and item["exception_id"] not in seen_unknown:
                        seen_unknown.add(item["exception_id"])
                        clean_unk = {k: v for k, v in item.items() if k != "status"}
                        chunk_unknown.append(clean_unk)
                        all_unknown.append(clean_unk)

            if chunk_true:
                chunk_true.sort(key=lambda x: (_SEVERITY_RANK.get(x["severity"], 3), x["exception_id"]))
                metadata["active_violations"] = chunk_true
                banner = ["Exception triggered by this dataset:"]
                for v in chunk_true:
                    if compact_banners:
                        banner.append(
                            f"- [{v['severity'].upper()}] {v['title']}: {v['override_action']}"
                        )
                    else:
                        banner.append(
                            f"- {v['title']} ({v['severity']}). "
                            f"Why it applies: {v['trigger_reason']}. "
                            f"What to do instead: {v['override_action']} "
                            f"Source: {v['source']}"
                        )
                updated.content = "\n".join(banner) + "\n\n" + updated.content
            if chunk_unknown:
                metadata["unknown_exception_conditions"] = [u["exception_id"] for u in chunk_unknown]

            updated.metadata = metadata
            expanded.append(updated)

        all_triggered.sort(key=lambda x: (_SEVERITY_RANK.get(x["severity"], 3), x["exception_id"]))
        all_unknown.sort(key=lambda x: (_SEVERITY_RANK.get(x["severity"], 3), x["exception_id"]))
        return expanded, all_triggered, all_unknown

    def generate_report(self) -> OKFFusionReport:
        """Produce an audit report summarizing the fused bundle."""
        if not self.fused_documents:
            self.fuse_knowledge()

        total_exceptions = sum(len(d.exceptions) for d in self.fused_documents.values())
        links = []
        for d in self.fused_documents.values():
            for e in d.exceptions:
                links.append({
                    "rule": d.title,
                    "exception": e.title,
                    "rule_sources": [s.display_citation() for s in d.base_sources],
                    "exception_source": e.source.display_citation() if e.source else "None",
                    "severity": e.severity,
                })

        return OKFFusionReport(
            total_concepts=len(self.concepts),
            total_rules=len(self.fused_documents),
            total_exceptions=total_exceptions,
            fused_documents_count=len(self.fused_documents),
            cross_page_links=links,
        )
