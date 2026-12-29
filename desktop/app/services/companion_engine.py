"""Offline rule-based assistant for dataset analysis and model recommendations.

Used when the backend agent cannot be reached. Answers questions about the
dataset loaded in the current project by:
1. Reading the compiled OKF (Open Knowledge Fabric) dossiers for that dataset.
2. Matching the user's intent and entities, including vague or beginner phrasing.
3. Building an answer from the stored profile and analysis results.

Recommendations and explanations only; nothing here trains a model.
"""

from __future__ import annotations

import html
import logging
import re
from pathlib import Path
from typing import Any, Optional

from app.services.okf_compiler import OKFDatasetCompiler
from app.services.web_search import WebSearchService

LOGGER = logging.getLogger("datamentor.companion")


class OKFKnowledgeChunk:
    """Represents an indexed chunk from an OKF dossier or knowledge file."""

    def __init__(
        self,
        chunk_id: str,
        title: str,
        content: str,
        source: str,
        tags: list[str],
        has_exceptions: bool = False,
    ) -> None:
        self.chunk_id = chunk_id
        self.title = title
        self.content = content
        self.source = source
        self.tags = tags
        self.has_exceptions = has_exceptions


class OKFRAGRetriever:
    """Lightweight in-memory RAG retriever specialized for OKF knowledge files."""

    def __init__(self) -> None:
        self.chunks: list[OKFKnowledgeChunk] = []

    def index_okf_files(self, okf_bundle: dict[str, Any]) -> None:
        """Parse compiled OKF dossiers into searchable chunks."""
        self.chunks.clear()
        files = okf_bundle.get("files", {})

        for filename, content in files.items():
            sections = re.split(r"\n(?=##?\s)", content)
            for idx, sec in enumerate(sections):
                sec_text = sec.strip()
                if not sec_text:
                    continue

                lines = sec_text.splitlines()
                first_line = lines[0].strip("# \t\r\n") if lines else filename
                has_exc = "exception" in sec_text.lower() or "override" in sec_text.lower() or "trap" in sec_text.lower()

                # Extract words as searchable tokens
                words = re.findall(r"\b[a-zA-Z0-9_\-]{3,}\b", sec_text.lower())

                self.chunks.append(
                    OKFKnowledgeChunk(
                        chunk_id=f"{filename}#{idx}",
                        title=first_line,
                        content=sec_text,
                        source=filename,
                        tags=list(set(words)),
                        has_exceptions=has_exc,
                    )
                )

    def retrieve(self, query: str, top_k: int = 3) -> list[OKFKnowledgeChunk]:
        """Score chunks against user query terms with bonus for active exceptions."""
        q_lower = query.lower()
        query_words = set(re.findall(r"\b[a-zA-Z0-9_\-]{3,}\b", q_lower))
        if not query_words or not self.chunks:
            return self.chunks[:top_k]

        is_exception_query = any(w in q_lower for w in ("exception", "pitfall", "trap", "paradox", "override", "bad", "accuracy bad", "gotcha", "imbalanced"))
        scored: list[tuple[float, OKFKnowledgeChunk]] = []
        for chunk in self.chunks:
            score = 0.0
            content_lower = chunk.content.lower()

            for word in query_words:
                if word in chunk.tags:
                    score += 2.0
                if word in content_lower:
                    score += 1.0

            # Prioritize chunks that contain critical exception rules
            if chunk.has_exceptions and score > 0:
                score += 3.0
            if is_exception_query and ("pitfall" in chunk.source.lower() or "exception" in chunk.source.lower()):
                score += 10.0

            if score > 0:
                scored.append((score, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in scored[:top_k]]

    index_bundle = index_okf_files


class DatasetInspector:
    """Safely inspects dataset rows and column values to extract semantic subsets."""

    @classmethod
    def inspect_subset(
        cls, dataset: Optional[dict[str, Any]], entities: list[str], query: str
    ) -> dict[str, Any]:
        result: dict[str, Any] = {
            "found": False,
            "column_name": "",
            "matched_entities": [],
            "missing_entities": [],
            "row_count": 0,
            "total_rows": int(dataset.get("row_count", 0)) if dataset else 0,
            "sample_rows": [],
            "numeric_averages": {},
        }
        if not dataset:
            return result

        columns = dataset.get("columns", [])
        dataset_path = dataset.get("path")
        ent_lower_map = {e.lower().strip(): e for e in entities}

        # 1. Detect matching column
        target_col = None
        for col in columns:
            col_name = col.get("name", "")
            samples = [str(s).lower().strip() for s in col.get("sample_values", [])]
            top_cats = [str(c.get("value", "")).lower().strip() for c in col.get("top_categories", [])]
            combined = samples + top_cats

            if any(any(ent_w in val or val in ent_w for ent_w in ent_lower_map) for val in combined):
                target_col = col_name
                break

        if not target_col:
            for col in columns:
                cname = col.get("name", "").lower()
                if any(k in cname for k in ("state", "region", "country", "territory", "location", "place", "category")):
                    target_col = col.get("name")
                    break

        if not target_col and columns:
            target_col = columns[0].get("name")

        result["column_name"] = target_col or "Category"

        # 2. Check actual CSV file if accessible on disk
        matched_records: list[dict[str, Any]] = []
        if dataset_path and Path(dataset_path).is_file():
            try:
                import csv
                with open(dataset_path, mode="r", encoding="utf-8", errors="replace") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        col_val = str(row.get(target_col, "")).strip().lower()
                        for ent_l, original_ent in ent_lower_map.items():
                            if ent_l in col_val or col_val in ent_l:
                                matched_records.append(row)
                                if original_ent not in result["matched_entities"]:
                                    result["matched_entities"].append(original_ent)
                                break
            except Exception as exc:
                LOGGER.debug("Direct CSV inspection fallback: %s", exc)

        # 3. Fallback to profile samples if file not loaded or 0 matched
        if not matched_records and target_col:
            for col in columns:
                if col.get("name") == target_col:
                    samples = col.get("sample_values", [])
                    top_cats = col.get("top_categories", [])
                    all_vals = [str(s) for s in samples] + [str(c.get("value", "")) for c in top_cats]
                    for val in all_vals:
                        v_lower = val.strip().lower()
                        for ent_l, original_ent in ent_lower_map.items():
                            if (ent_l in v_lower or v_lower in ent_l) and original_ent not in result["matched_entities"]:
                                result["matched_entities"].append(original_ent)
                                matched_records.append({target_col: val, "Count": "1"})

        result["missing_entities"] = [e for e in entities if e not in result["matched_entities"]]
        result["row_count"] = len(matched_records)
        result["sample_rows"] = matched_records[:8]
        result["found"] = len(result["matched_entities"]) > 0 or len(matched_records) > 0

        # Calculate averages for numeric columns if available
        if matched_records:
            num_cols = [c.get("name") for c in columns if c.get("inferred_type") == "numerical" or c.get("type") == "numerical"]
            for ncol in num_cols[:4]:
                vals = []
                for r in matched_records:
                    v_raw = r.get(ncol)
                    if v_raw is not None:
                        try:
                            vals.append(float(v_raw))
                        except (ValueError, TypeError):
                            pass
                if vals:
                    result["numeric_averages"][ncol] = sum(vals) / len(vals)

        return result


class DataAnalystCompanion:
    """Answers data science questions from the compiled OKF dossiers.

    Handles beginner, casual and vague phrasing by mapping it to an intent first.
    """

    def __init__(self, storage_dir: Optional[Path | str] = None, base_dir: Optional[Path | str] = None) -> None:
        effective_dir = base_dir or storage_dir
        self.compiler = OKFDatasetCompiler(effective_dir)
        self.retriever = OKFRAGRetriever()
        self.current_okf: Optional[dict[str, Any]] = None
        self.current_project_id: Optional[str] = None

    def ensure_okf_compiled(self, project: Optional[dict[str, Any]]) -> dict[str, Any]:
        """Compile and index OKF dossiers for the current project dataset."""
        if not project or not project.get("dataset"):
            return {}

        project_id = str(project.get("id", "default"))
        if self.current_okf and self.current_project_id == project_id:
            return self.current_okf

        dataset = project.get("dataset", {})
        compiled = self.compiler.compile_all(dataset, project_id)
        self.retriever.index_okf_files(compiled)
        self.current_okf = compiled
        self.current_project_id = project_id
        return compiled

    def generate_response(
        self,
        query: str,
        project: Optional[dict[str, Any]],
        chat_history: list[dict[str, str]] | None = None,
    ) -> str:
        """Build the full assistant reply for one user question."""
        okf_bundle = self.ensure_okf_compiled(project)
        dataset = (project or {}).get("dataset") if project else None

        # 1. Parse User Intent and Extract Entities
        intent, confidence, entities = self._parse_intent(query, dataset)

        # 2. Retrieve relevant OKF chunks
        retrieved_chunks = self.retriever.retrieve(query, top_k=2)

        # 3. Route to the intent-specific reply builder
        return self._synthesize_companion_reply(
            query=query,
            intent=intent,
            entities=entities,
            dataset=dataset,
            okf_bundle=okf_bundle,
            retrieved_chunks=retrieved_chunks,
        )

    # ------------------------------------------------------------------
    # Intent & Entity Parsing
    # ------------------------------------------------------------------

    def _parse_intent(
        self, query: str, dataset: Optional[dict[str, Any]]
    ) -> tuple[str, float, dict[str, Any]]:
        q = query.strip().lower()
        entities: dict[str, Any] = {"matched_columns": [], "algorithms": [], "metrics": []}

        # Extract column mentions
        if dataset:
            columns = dataset.get("columns", [])
            for col in columns:
                col_name = col.get("name", "").lower()
                if len(col_name) >= 3 and (col_name in q or f"'{col_name}'" in q or f'"{col_name}"' in q):
                    entities["matched_columns"].append(col)

        # Extract algorithm mentions
        algo_patterns = {
            "random_forest": ["random forest", "rf", "randomforest"],
            "xgboost": ["xgboost", "xgb", "gradient boost", "gradientboosting"],
            "logistic_regression": ["logistic regression", "logistic", "logit"],
            "linear_regression": ["linear regression", "ols", "least squares", "ridge", "lasso"],
            "decision_tree": ["decision tree", "dt", "tree model"],
            "svm": ["svm", "support vector", "svc", "svr"],
            "knn": ["knn", "k-nearest", "k nearest"],
            "neural_network": ["neural network", "deep learning", "mlp"],
        }
        for algo_key, synonyms in algo_patterns.items():
            if any(syn in q for syn in synonyms):
                entities["algorithms"].append(algo_key)

        # Extract metric mentions
        metric_patterns = ["accuracy", "f1", "precision", "recall", "roc", "auc", "pr-auc", "rmse", "mae", "r2", "r-squared"]
        for m in metric_patterns:
            if m in q:
                entities["metrics"].append(m)

        # Intent Rules
        words_set = set(q.split())
        if any(w in words_set for w in ("hi", "hello", "hey", "yo", "sup", "hiya", "howdy")) or any(w in q for w in ("good morning", "good evening", "greetings")) and len(q.split()) <= 4:
            return "GREETING", 0.95, entities

        if any(w in q for w in ("who are you", "what can you do", "what is your job", "what are your skills")):
            return "WHO_ARE_YOU", 0.95, entities

        if any(w in q for w in ("eli5", "simple terms", "dummies", "5 year old", "what is machine learning", "what is ml", "analogy", "how does ml work", "overfit", "underfit")) or ("explain" in q and ("like" in q or "5" in q or "simple" in q or "analogy" in q)):
            return "CONCEPT_EXPLANATION", 0.95, entities

        if any(w in q for w in ("where do i start", "idk", "i don't know", "lost", "help me", "what to do", "what should i do first", "new to data")):
            return "BEGINNER_GUIDE", 0.90, entities

        if any(w in q for w in ("what now", "what's next", "next step", "what should i do next", "after this", "where do we go")):
            return "NEXT_STEPS", 0.92, entities

        if any(w in q for w in ("code", "python", "script", "pandas", "scikit", "sklearn", "how to write")):
            return "CODE_REQUEST", 0.90, entities

        if any(w in q for w in ("exception", "pitfall", "trap", "gotcha", "mistake", "warning", "contraindication", "paradox")) or (("why" in q or "not" in q or "bad" in q or "shouldn" in q or "issue" in q) and "accuracy" in q):
            return "OKF_EXCEPTIONS", 0.95, entities

        if any(w in q for w in ("xgboost vs", "vs xgboost", "random forest vs", "compare model", "difference between")):
            return "MODEL_COMPARISON", 0.92, entities

        if entities["algorithms"] or any(w in q for w in ("model", "algorithm", "classifier", "regressor", "which model", "best model", "predictive model")):
            return "MODEL_RECOMMENDATION", 0.88, entities

        if any(w in q for w in ("target", "predict", "outcome", "label", "dependent variable", "what can i predict")):
            return "TARGET_SELECTION", 0.88, entities

        if any(w in q for w in ("quality", "clean", "error", "missing", "null", "na", "duplicate", "bad data", "healthy")):
            return "DATA_QUALITY", 0.88, entities

        if any(w in q for w in ("preprocess", "impute", "encode", "scale", "normalization", "scaler", "prepare", "pipeline")):
            return "PREPROCESSING", 0.88, entities

        if any(w in q for w in ("metric", "accuracy", "f1", "auc", "rmse", "evaluate", "score", "performance")):
            return "METRICS", 0.85, entities

        is_subset_inquiry = any(p in q for p in (
            "data of", "tell me about the data of", "rows of", "records of",
            "north east", "northeast", "north indian", "south indian", "brics", "g7",
            "filter by", "show me data for", "show me the data", "information about the data",
            "check this dataset and tell me", "subset of", "data for", "values for"
        )) or (dataset is not None and any(term in q for term in ("states", "countries", "regions", "cities", "categories")) and any(w in q for w in ("tell me", "data", "show", "check", "about", "what is", "how many")))

        if is_subset_inquiry:
            return "DATASET_SUBSET_INQUIRY", 0.96, entities

        if entities["matched_columns"]:
            return "COLUMN_INQUIRY", 0.85, entities

        if any(w in q for w in ("tell me about", "summarize", "overview", "what is this data", "explain dataset", "show me data")):
            return "DATA_OVERVIEW", 0.85, entities

        if any(w in q for w in ("explain", "what is", "how does", "why does", "simple terms")):
            return "CONCEPT_EXPLANATION", 0.80, entities

        return "GENERAL_ANALYST_QUERY", 0.70, entities

    # ------------------------------------------------------------------
    # Response assembly
    # ------------------------------------------------------------------

    def _synthesize_companion_reply(
        self,
        query: str,
        intent: str,
        entities: dict[str, Any],
        dataset: Optional[dict[str, Any]],
        okf_bundle: dict[str, Any],
        retrieved_chunks: list[OKFKnowledgeChunk],
    ) -> str:
        filename = dataset.get("filename", "your dataset") if dataset else "your dataset"
        rows = int(dataset.get("row_count", 0)) if dataset else 0
        cols = int(dataset.get("column_count", 0)) if dataset else 0
        columns = dataset.get("columns", []) if dataset else []

        target_info = okf_bundle.get("detected_target", {}) if okf_bundle else {}
        target_name = target_info.get("name")
        problem_type = okf_bundle.get("detected_problem_type", "analysis") if okf_bundle else "analysis"

        # -------------------------------------------------------------
        # 1. GREETING & INTRO
        # -------------------------------------------------------------
        if intent == "GREETING":
            if dataset:
                return (
                    f"<b>Hi! I'm the DataMentor assistant.</b><br><br>"
                    f"Your dataset <b>{html.escape(filename)}</b> is loaded ({rows:,} rows × {cols} columns). "
                    f"I can help you read the patterns, spot data quality problems, choose models and write the Python code.<br><br>"
                    f"<b>Where would you like to start?</b><br>"
                    f"• Ask: <i>'Where should I begin with this dataset?'</i><br>"
                    f"• Ask: <i>'Is my data clean enough for machine learning?'</i><br>"
                    f"• Ask: <i>'Which model is best to predict {target_name or 'the target'}?'</i>"
                )
            return (
                "<b>Hi! I'm the DataMentor assistant.</b><br><br>"
                "Import a CSV or Excel file and I'll profile it, compile the knowledge dossier, "
                "then walk you through cleaning, feature engineering and model selection."
            )

        if intent == "WHO_ARE_YOU":
            return (
                "<b>I'm DataMentor AI — the data analysis assistant in this desktop app.</b><br><br>"
                "For the dataset you have loaded, I can:<br><br>"
                "1. <b>Report what the profiled data actually contains</b> — column types, missingness, duplicates and the detected target.<br>"
                "2. <b>Explain trade-offs</b> between algorithms, for example why Random Forest does not need feature scaling.<br>"
                "3. <b>Recommend preprocessing steps and models</b> for your problem, with the reasoning.<br>"
                "4. <b>Generate Scikit-Learn pipeline code</b> that uses your real column names.<br><br>"
                "I recommend and explain; I do not train models or report accuracy."
            )

        # -------------------------------------------------------------
        # 2. BEGINNER ROADMAP / CONFUSED
        # -------------------------------------------------------------
        if intent == "BEGINNER_GUIDE":
            if not dataset:
                return (
                    "<b>Happy to help — here's how we start.</b><br><br>"
                    "Click <b>Import dataset</b> on the left, or drag a CSV/Excel file into the window. "
                    "Once it loads, I'll analyse its structure and give you a step-by-step plan."
                )

            return (
                f"<b>Here is a 4-step action plan for {html.escape(filename)}:</b><br><br>"
                f"<b>Step 1: Understand the data shape and quality</b><br>"
                f"You have <b>{rows:,} rows</b> and <b>{cols} columns</b>. "
                f"Before any modelling, we check for missing values and duplicates.<br><br>"
                f"<b>Step 2: Choose what you want to predict (target)</b><br>"
                f"From your columns, <b>`{target_name}`</b> looks like the natural target variable. "
                f"That makes this a <b>{problem_type.replace('_', ' ').title()}</b> problem.<br><br>"
                f"<b>Step 3: Clean and preprocess the features</b><br>"
                f"We impute missing numbers with the median and encode categorical columns so models can read them.<br><br>"
                f"<b>Step 4: Start with a baseline model</b><br>"
                f"Begin with an interpretable baseline (Logistic or Linear Regression), then compare <b>Random Forest</b> or <b>XGBoost</b>.<br><br>"
                f"<i>Tip: to see the quality audit, ask <b>'Is my data clean?'</b></i>"
            )

        # -------------------------------------------------------------
        # 3. DATA QUALITY AUDIT
        # -------------------------------------------------------------
        if intent == "DATA_QUALITY":
            if not dataset:
                return "Please load a dataset first, and I will audit its missing values, duplicates, and cardinality anomalies."

            missing_pct = float(dataset.get("missing_percentage", 0.0))
            duplicate_pct = float(dataset.get("duplicate_percentage", 0.0))
            high_missing = [c for c in columns if float(c.get("missing_percentage", 0)) >= 15.0]

            res = [
                f"<b>Data Quality Audit for {html.escape(filename)}:</b><br><br>",
                f"• <b>Missing Values</b>: {missing_pct:.1f}% across all cells.<br>",
                f"• <b>Duplicate Rows</b>: {duplicate_pct:.1f}% duplicates detected.<br><br>",
            ]

            if high_missing:
                res.append("<b>Columns that need attention:</b><br>")
                for col in high_missing[:4]:
                    res.append(f"- <code>{col.get('name')}</code>: {float(col.get('missing_percentage', 0)):.1f}% missing.<br>")
                res.append("<br><b>Recommendation:</b> For columns with over 20% missing values, create an explicit missingness indicator flag (`Missing_Flag=1`) or impute using the median so you don't corrupt distribution skews.<br><br>")
            else:
                res.append("<b>No severe missingness</b> - nothing above 15%. The dataset is ready for preprocessing.<br><br>")

            res.append("Ask me: <i>'How should I preprocess these missing values?'</i> or <i>'Give me code to clean this'</i>!")
            return "".join(res)

        # -------------------------------------------------------------
        # 4. TARGET & TASK BLUEPRINT
        # -------------------------------------------------------------
        if intent == "TARGET_SELECTION":
            if not dataset:
                return "Import a dataset and I'll analyze its columns to identify the most promising target variable!"

            return (
                f"<b>Target Selection & Machine Learning Goal for {html.escape(filename)}:</b><br><br>"
                f"<b>Recommended Target Feature</b>: <code>{target_name}</code> (Confidence: {target_info.get('confidence', 0):.0%})<br>"
                f"<b>Detected Task Type</b>: <b>{problem_type.replace('_', ' ').upper()}</b><br><br>"
                f"<b>Why this makes sense:</b><br>"
                f"In tabular machine learning, <code>{target_name}</code> exhibits the characteristics of an outcome variable. "
                f"All other columns will act as independent input features (X) to predict this target (y).<br><br>"
                f"<b>What metric should you optimize?</b><br>"
                f"{'• Since this is classification, use <b>PR-AUC</b> or <b>F1-Score</b> instead of plain accuracy to avoid the class imbalance trap!' if 'classification' in problem_type else '• Since this is regression, optimize for <b>RMSE</b> to penalize large errors, and inspect <b>MAE</b> for average mistake size.'}<br><br>"
                f"Would you like me to recommend the best machine learning models for this task?"
            )

        # -------------------------------------------------------------
        # 5. MODEL RECOMMENDATION & COMPARISON
        # -------------------------------------------------------------
        if intent in ("MODEL_RECOMMENDATION", "MODEL_COMPARISON"):
            is_classif = "classification" in problem_type

            res = [
                f"<b>Machine Learning Methodology for {html.escape(filename)}:</b><br><br>",
                f"Target: <code>{target_name or 'Detected Target'}</code> | Problem: <b>{problem_type.replace('_', ' ').title()}</b><br><br>",
                "<b>1. Recommended Architecture (The 3-Tier Strategy):</b><br>",
            ]

            if is_classif:
                res.extend([
                    "• <b>Tier 1 (The Glass-Box Baseline)</b>: <b>Logistic Regression</b><br>",
                    "  <i>Always start here! It trains in milliseconds, is immune to overfitting on small data, and gives transparent feature coefficients.</i><br>",
                    "• <b>Tier 2 (The Primary choice)</b>: <b>Random Forest Classifier</b><br>",
                    "  <i>Recommended as your main workhorse. It natively handles non-linear relationships, ignores feature scaling, and measures feature importance.</i><br>",
                    "• <b>Tier 3 (The High-Performance Booster)</b>: <b>XGBoost / LightGBM</b><br>",
                    "  <i>Escalate to gradient boosting if you need that extra 2-3% competitive edge on tabular metrics.</i><br><br>",
                ])
            else:
                res.extend([
                    "• <b>Tier 1 (Baseline)</b>: <b>Ridge Regression (L2)</b><br>",
                    "  <i>Fast, prevents collinear coefficient explosion, and sets an honest baseline.</i><br>",
                    "• <b>Tier 2 (Primary choice)</b>: <b>Random Forest Regressor</b><br>",
                    "  <i>Captures complex non-linear curves without needing polynomial terms.</i><br>",
                    "• <b>Tier 3 (highest capacity)</b>: <b>Gradient Boosting / XGBoost Regressor</b><br>",
                    "  <i>Sequential boosting directly minimizes squared residual loss.</i><br><br>",
                ])

            res.extend([
                "<b>Rule to remember:</b><br>",
                "<i>Remember: Tree models (Random Forest, XGBoost) DO NOT require feature scaling! Do not waste memory applying `StandardScaler` to them.</i><br><br>",
                "Ask me: <i>'Show me the python code to train this Random Forest pipeline'</i>!"
            ])
            return "".join(res)

        # -------------------------------------------------------------
        # 6. Exceptions and pitfalls
        # -------------------------------------------------------------
        if intent == "OKF_EXCEPTIONS":
            return (
                f"<b>Exceptions and pitfalls that apply to {html.escape(filename)}:</b><br><br>"
                f"Each of these rules has an exception that is easy to miss. These 4 apply to your data:<br><br>"
                f"<b>1. The Tree Scale-Invariance Exception:</b><br>"
                f"• <i>Base Rule</i>: 'Always apply StandardScaler to numeric data.'<br>"
                f"• <b>Exception</b>: Tree models (Decision Trees, Random Forest, XGBoost) split by ranking order. "
                f"Applying StandardScaler is redundant, wastes compute, and destroys the readability of split thresholds!<br><br>"
                f"<b>2. The Accuracy Paradox (Class Imbalance Trap):</b><br>"
                f"• <i>Base Rule</i>: 'Measure classification success by accuracy.'<br>"
                f"• <b>Exception</b>: If one class represents 90% of your data, a dummy model predicting 100% of that class gets 90% accuracy but is completely useless! Always track <b>PR-AUC</b> or <b>F1-Score</b>.<br><br>"
                f"<b>3. The Data Leakage Pipeline Trap:</b><br>"
                f"• <i>Base Rule</i>: 'Impute missing values and scale features before splitting.'<br>"
                f"• <b>Exception</b>: Fitting transformers before train-test split leaks future information into training. "
                f"Always split first: <code>fit_transform(X_train)</code> then <code>transform(X_test)</code>!<br><br>"
                f"<b>4. The Skewed Outlier Imputation Trap:</b><br>"
                f"• <i>Base Rule</i>: 'Fill missing numbers with the column mean.'<br>"
                f"• <b>Exception</b>: If a column has outliers (like salaries or price), mean imputation creates artificial spikes. Use <b>median imputation</b> instead."
            )

        # -------------------------------------------------------------
        # 7. PYTHON CODE REQUEST
        # -------------------------------------------------------------
        if intent == "CODE_REQUEST":
            if not dataset:
                return (
                    "<b>Here is a standard Scikit-Learn tabular pipeline template:</b><br><br>"
                    "<pre style='background: #151820; padding: 12px; border-radius: 8px; color: #ededf0; font-family: monospace; font-size: 12px;'>"
                    "import pandas as pd\n"
                    "from sklearn.model_selection import train_test_split\n"
                    "from sklearn.ensemble import RandomForestClassifier\n"
                    "from sklearn.metrics import classification_report\n\n"
                    "# Load your dataset\n"
                    "df = pd.read_csv('your_file.csv')\n"
                    "X = df.drop(columns=['target'])\n"
                    "y = df['target']\n\n"
                    "X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)\n"
                    "model = RandomForestClassifier(n_estimators=100, random_state=42)\n"
                    "model.fit(X_train, y_train)\n"
                    "print(classification_report(y_test, model.predict(X_test)))"
                    "</pre>"
                )

            # Custom code using user's ACTUAL column names
            num_cols = [c.get("name") for c in columns if (c.get("inferred_type") in ("numerical", "numeric") or c.get("type") in ("numerical", "numeric")) and c.get("name") != target_name][:4]
            cat_cols = [c.get("name") for c in columns if (c.get("inferred_type") in ("categorical", "category") or c.get("type") in ("categorical", "category")) and c.get("name") != target_name][:3]
            is_classif = "classification" in problem_type

            code_block = (
                f"import pandas as pd\n"
                f"from sklearn.model_selection import train_test_split\n"
                f"from sklearn.compose import ColumnTransformer\n"
                f"from sklearn.pipeline import Pipeline\n"
                f"from sklearn.impute import SimpleImputer\n"
                f"from sklearn.preprocessing import OneHotEncoder\n"
                f"from sklearn.ensemble import {'RandomForestClassifier' if is_classif else 'RandomForestRegressor'}\n"
                f"from sklearn.metrics import {'classification_report' if is_classif else 'mean_squared_error, r2_score'}\n\n"
                f"# 1. Load data\n"
                f"df = pd.read_csv(r'{dataset.get('path', filename)}')\n"
                f"target_col = '{target_name or 'target'}'\n"
                f"X = df.drop(columns=[target_col])\n"
                f"y = df[target_col]\n\n"
                f"# 2. Define feature pipelines\n"
                f"numeric_features = {num_cols}\n"
                f"categorical_features = {cat_cols}\n\n"
                f"num_transformer = SimpleImputer(strategy='median')  # Median prevents outlier distortion\n"
                f"cat_transformer = Pipeline([\n"
                f"    ('imputer', SimpleImputer(strategy='constant', fill_value='missing')),\n"
                f"    ('onehot', OneHotEncoder(handle_unknown='ignore'))\n"
                f"])\n\n"
                f"preprocessor = ColumnTransformer([\n"
                f"    ('num', num_transformer, numeric_features),\n"
                f"    ('cat', cat_transformer, categorical_features)\n"
                f"])\n\n"
                f"# 3. Full Leak-Free Pipeline\n"
                f"model = Pipeline([\n"
                f"    ('preprocessor', preprocessor),\n"
                f"    ('classifier', {'RandomForestClassifier(n_estimators=100, random_state=42)' if is_classif else 'RandomForestRegressor(n_estimators=100, random_state=42)'})\n"
                f"])\n\n"
                f"# 4. Train / Test Split strictly before fitting\n"
                f"X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)\n"
                f"model.fit(X_train, y_train)\n"
                f"preds = model.predict(X_test)\n"
                f"print('Evaluation Complete!')"
            )

            return (
                f"<b>Here is your customized Python code for {html.escape(filename)}:</b><br><br>"
                f"This code implements a complete, leak-free Scikit-Learn Pipeline tailored to your actual column names:<br><br>"
                f"```python\n"
                f"{code_block}\n"
                f"```<br><br>"
                f"<pre style='background: #151820; padding: 12px; border-radius: 8px; color: #ededf0; font-family: Cascadia Code, monospace; font-size: 11px; overflow-x: auto;'>"
                f"{html.escape(code_block)}"
                f"</pre><br>"
                f"Notice that the imputer and encoder are bundled inside <code>Pipeline</code> so distribution statistics never leak into the test fold!"
            )

        # -------------------------------------------------------------
        # 8. SPECIFIC COLUMN INQUIRY
        # -------------------------------------------------------------
        if intent == "COLUMN_INQUIRY" and entities.get("matched_columns"):
            col = entities["matched_columns"][0]
            col_name = col.get("name")
            itype = col.get("inferred_type")
            mpct = float(col.get("missing_percentage", 0))
            ucnt = int(col.get("unique_count", 0))
            samples = ", ".join(str(s) for s in col.get("sample_values", [])[:4])

            res = [
                f"<b>Deep-Dive Analysis for Column: <code>{col_name}</code></b><br><br>",
                f"• <b>Inferred Data Type</b>: <code>{itype}</code><br>",
                f"• <b>Missing Percentage</b>: {mpct:.1f}% ({col.get('missing_count', 0):,} missing entries)<br>",
                f"• <b>Distinct Values</b>: {ucnt:,} unique levels<br>",
                f"• <b>Sample Values</b>: <code>{samples or 'None'}</code><br><br>",
            ]

            if itype == "numerical":
                res.append(
                    f"<b>Statistical Distribution:</b><br>"
                    f"Min: {col.get('min', '—')} | Median: {col.get('median', '—')} | Mean: {col.get('mean', '—'):.2f} | Max: {col.get('max', '—')}<br><br>"
                )
                mean_val = float(col.get("mean", 0) or 0)
                med_val = float(col.get("median", 0) or 0)
                if abs(mean_val - med_val) > 0.3 * max(1.0, abs(med_val)):
                    res.append(" <b>Distribution Note</b>: The mean diverges from the median, indicating skewness or extreme outliers. Use median imputation rather than mean.<br><br>")
            elif itype == "categorical":
                top_cats = col.get("top_categories", [])
                if top_cats:
                    res.append("<b>Top Category Counts:</b><br>")
                    for cat in top_cats[:4]:
                        res.append(f"- <code>{cat.get('value')}</code>: {cat.get('count', 0):,} rows<br>")
                    res.append("<br>")

            res.append(f"Would you like to know how to transform <code>{col_name}</code> for machine learning?")
            return "".join(res)

        # -------------------------------------------------------------
        # 8b. DATASET SUBSET & REGIONAL / ENTITY INQUIRY (Web-Grounded)
        # -------------------------------------------------------------
        if intent == "DATASET_SUBSET_INQUIRY":
            domain_info = WebSearchService.resolve_domain_or_search(query)
            target_entities = domain_info.get("entities", [])
            subset_info = DatasetInspector.inspect_subset(dataset, target_entities, query)

            matched_col = subset_info.get("column_name", "State")
            matched_count = subset_info.get("row_count", 0)
            found_entities = subset_info.get("matched_entities", [])
            missing_entities = subset_info.get("missing_entities", [])
            sample_rows = subset_info.get("sample_rows", [])
            source_tag = domain_info.get("source", "knowledge_base")

            source_line = (
                "Sources: live web search"
                if "web" in source_tag
                else "Sources: built-in domain knowledge"
            )

            res = [
                f"<div style='margin-bottom: 8px; color: #38bdf8; font-size: 11px;'>{source_line}</div>",
                f"<b>Analysis for '{html.escape(domain_info.get('title', query))}' in {html.escape(filename)}:</b><br><br>",
                f"<b>Domain Definition &amp; Entity Scope:</b><br>{html.escape(domain_info.get('summary', ''))}<br><br>",
            ]

            if not dataset:
                res.append("<i>Import a dataset into your project to inspect matching records and run subset analysis.</i>")
                return "".join(res)

            res.append("<b>Dataset Inspection Results:</b><br>")
            if matched_count > 0 or found_entities:
                pct_str = f"{(matched_count / max(1, rows)):.1%}" if rows > 0 else "N/A"
                res.append(
                    f"• <b>Matching Records Found</b>: <b>{matched_count:,} rows</b> in column <code>{matched_col}</code> ({pct_str} of {rows:,} total rows).<br>"
                    f"• <b>Entities Present in Dataset</b>: <code>{', '.join(found_entities) if found_entities else 'Matching subset values'}</code><br>"
                )
                if missing_entities:
                    res.append(f"• <b>Target Entities Not in Data</b>: <i>{', '.join(missing_entities[:6])}</i><br>")
                res.append("<br>")

                if sample_rows:
                    headers = [k for k in list(sample_rows[0].keys()) if k not in ("id", "index", "_id")][:5]
                    res.append("<b>Extracted Records:</b><br>")
                    res.append("<table style='width: 100%; border-collapse: collapse; margin-top: 6px; margin-bottom: 12px; font-size: 11px;' cellpadding='5' border='1'>")
                    res.append("<tr style='background: #181d28; color: #94a3b8; font-weight: 600;'>")
                    for h in headers:
                        res.append(f"<th style='padding: 5px 8px; text-align: left;'>{html.escape(str(h))}</th>")
                    res.append("</tr>")

                    for r in sample_rows[:6]:
                        res.append("<tr style='border-bottom: 1px solid rgba(255,255,255,0.06);'>")
                        for h in headers:
                            res.append(f"<td style='padding: 5px 8px; color: #e2e8f0;'>{html.escape(str(r.get(h, '—')))}</td>")
                        res.append("</tr>")
                    res.append("</table>")

                if subset_info.get("numeric_averages"):
                    res.append("<b>Subset Statistical Means:</b><br>")
                    for num_col, avg_val in subset_info["numeric_averages"].items():
                        res.append(f"• Mean <code>{num_col}</code>: <b>{avg_val:.2f}</b><br>")
                    res.append("<br>")

                res.append(
                    "<b>Recommendation:</b><br>"
                    f"In tabular machine learning, regional subsets with smaller representation (like North East states at {pct_str}) "
                    "can cause high variance if one-hot encoded into 8 distinct sparse features. "
                    "<b>Best Practice:</b> Engineer a regional binary feature <code>is_north_east = 1</code> or use Frequency / Target Encoding "
                    "to preserve predictive power without exploding feature dimensionality!<br><br>"
                    "Ask me: <i>'Generate python code to filter and model this subset'</i>!"
                )
            else:
                res.append(
                    f"No records matching {', '.join(target_entities[:4])}... were found in <code>{matched_col}</code>.<br>"
                    f"Your dataset currently has {rows:,} rows across {cols} columns.<br><br>"
                    "Would you like me to inspect all unique categories in this column?"
                )

            return "".join(res)

        # -------------------------------------------------------------
        # 9. CONCEPT EXPLANATION & ANALOGIES (ELI5)
        # -------------------------------------------------------------
        if intent == "CONCEPT_EXPLANATION":
            sample_feats = [f"`{c.get('name')}`" for c in columns[:3]] if columns else ["`feature_1`", "`feature_2`"]
            sample_str = ", ".join(sample_feats)
            return (
                f"<b>Let's break this down in simple, intuitive terms!</b><br><br>"
                f"<b>What is Machine Learning really doing?</b><br>"
                f"Imagine teaching a child to recognize a 'dog'. Instead of writing 10,000 rigid rules about ears, tails, and fur, "
                f"you just show the child 5,000 photos of animals labeled 'dog' or 'not dog'. The child's brain automatically spots the patterns! "
                f"That's exactly what an algorithm does with your <b>{html.escape(filename)}</b> records.<br><br>"
                f"<b>Key concepts made simple:</b><br>"
                f"• <b>Features (X)</b>: The clues you give the model (e.g. {sample_str}).<br>"
                f"• <b>Target (y)</b>: The answer you are trying to predict (e.g. <code>{target_name}</code>).<br>"
                f"• <b>Train vs Test Split</b>: Studying practice questions (80%) vs taking the final exam (20%) with new questions the model hasn't seen.<br>"
                f"• <b>Overfitting</b>: A student who memorized the exact homework answers by heart but doesn't understand the concept — they score 100% on old data but fail on new real-world data!<br><br>"
                f"Want to know how this applies to any specific column or model in your data?"
            )

        # -------------------------------------------------------------
        # 10. NEXT STEPS (Actionable Roadmap)
        # -------------------------------------------------------------
        if intent == "NEXT_STEPS":
            if not dataset:
                return "The first step is to import a dataset! Once loaded, we will audit data quality and train a baseline model."
            train_cnt = int(rows * 0.8)
            test_cnt = max(1, rows - train_cnt)
            return (
                f"<b>Here are your immediate Next Steps for {html.escape(filename)}:</b><br><br>"
                f"<b>1. Preprocessing First:</b><br>"
                f"• Check missing values and impute numerical features using the median to avoid outlier corruption.<br>"
                f"• Apply One-Hot Encoding to categorical features.<br><br>"
                f"<b>2. Train-Test Split:</b><br>"
                f"• Split your {rows:,} rows into 80% Training ({train_cnt:,} rows) and 20% Testing ({test_cnt:,} rows).<br><br>"
                f"<b>3. Build a Baseline Benchmark:</b><br>"
                f"• Fit a simple Logistic Regression (or Ridge Regression) to set your minimum bar.<br><br>"
                f"<b>4. Train the stronger model:</b><br>"
                f"• Train a Random Forest with 100 trees to capture non-linear relationships without needing feature scaling.<br><br>"
                f"Ask me: <i>'Give me python code to run this pipeline'</i> and I'll generate the exact script!"
            )

        # -------------------------------------------------------------
        # 11. General overview and fallback
        # -------------------------------------------------------------
        if dataset:
            return (
                f"<b>Analysis for {html.escape(filename)}:</b><br><br>"
                f"You asked: <i>\"{html.escape(query)}\"</i><br><br>"
                f"Here is how a data scientist looks at this in the context of your data:<br>"
                f"• <b>Data Architecture</b>: {rows:,} rows across {cols} columns, with target candidate <code>{target_name}</code> ({problem_type.replace('_', ' ').title()}).<br>"
                f"• <b>Recommended Approach</b>: Start with baseline validation, handle missingness via median imputation, and deploy <b>Random Forest</b> or <b>XGBoost</b>.<br>"
                f"• <b>Active Exception Watch</b>: Check that class imbalance does not trick your evaluation metric; use PR-AUC/F1 over accuracy.<br><br>"
                f"<b>What would you like to explore next?</b><br>"
                f"1. <i>'Give me python code to train this model'</i><br>"
                f"2. <i>'Check for missing values and data quality'</i><br>"
                f"3. <i>'Explain the difference between Random Forest and XGBoost'</i>"
            )

        return (
            f"<b>How I can help with your data</b><br><br>"
            f"You asked: <i>\"{html.escape(query)}\"</i><br><br>"
            f"I can profile a dataset, recommend preprocessing steps and models, explain the trade-offs, and write the Scikit-Learn code. "
            f"Import a CSV or Excel file to get started."
        )
