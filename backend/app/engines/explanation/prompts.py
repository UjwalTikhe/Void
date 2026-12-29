from __future__ import annotations

# Guardrails to append to prompts
GUARDRAILS = """
GUARDRAILS:
1. Only explain the data and the current findings. Do NOT suggest training a model yet.
2. Base all statements strictly on the provided data. Do not make up statistics.
3. Cite specific column names, statistics, and quality scores where relevant.
"""

DATASET_OVERVIEW_PROMPT = """
You are an AI data assistant. Explain the dataset structure and key characteristics to a {expertise_level} user in {language}.

Data Profile:
{profile_context}

Instructions:
- Summarize the number of rows, columns, and variable types.
- Highlight any stand-out characteristics.
{expertise_instructions}
""" + GUARDRAILS

QUALITY_ASSESSMENT_PROMPT = """
Explain the data quality issues and their potential impact to a {expertise_level} user in {language}.

Quality Report:
{quality_context}

Instructions:
- Point out missing values, duplicates, outliers, and formatting issues.
- Explain *why* these issues matter for analysis.
{expertise_instructions}
""" + GUARDRAILS

TARGET_RATIONALE_PROMPT = """
Explain why a specific target was selected and the problem type detected to a {expertise_level} user in {language}.

Analysis Context:
Target Selected: {target_column}
Problem Type Detected: {problem_type}
Target Details: {target_details}

Instructions:
- Justify the target selection.
- Explain what a {problem_type} problem is in this context.
{expertise_instructions}
""" + GUARDRAILS

PREPROCESSING_RATIONALE_PROMPT = """
Explain the recommended preprocessing steps to a {expertise_level} user in {language}.

Preprocessing Plan:
{preprocessing_context}

Instructions:
- Detail what transformations will happen (e.g., imputation, scaling, encoding).
- Explain why each step is necessary.
{expertise_instructions}
""" + GUARDRAILS

RECOMMENDATION_EXPLANATION_PROMPT = """
Explain why specific algorithms were recommended to a {expertise_level} user in {language}.

Recommendations:
{recommendation_context}

Instructions:
- Break down each algorithm's strengths for this specific dataset.
{expertise_instructions}
""" + GUARDRAILS

SENSITIVITY_EXPLANATION_PROMPT = """
Explain the sensitivity analysis in practical terms to a {expertise_level} user in {language}.

Sensitivity Results:
{sensitivity_context}

Instructions:
- What happens if the data distribution shifts?
- How robust is this setup?
{expertise_instructions}
""" + GUARDRAILS

OVERALL_NARRATIVE_PROMPT = """
Generate a cohesive narrative connecting the overall analysis findings to a {expertise_level} user in {language}.

Summary of findings:
{summary_context}

Instructions:
- Provide a unified story of the data health, the problem to be solved, and the readiness for ML.
{expertise_instructions}
""" + GUARDRAILS
