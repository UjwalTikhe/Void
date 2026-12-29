from __future__ import annotations
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
from .schemas import (
    CodeGenerationRequest, GeneratedCode, CodeLanguage, 
    AnalysisType, CodeTemplate
)
from app.llm.factory import get_llm_provider
from app.llm.schemas import LLMRequest, LLMMessage
from app.core.exceptions import LLMProviderError

logger = logging.getLogger(__name__)

class CodeGeneratorService:
    """Service for generating data analysis code in multiple languages."""
    
    def __init__(self):
        self.code_templates = self._initialize_templates()
        self.language_specific_prompts = {
            CodeLanguage.PYTHON: self._get_python_prompt(),
            CodeLanguage.R: self._get_r_prompt(),
            CodeLanguage.SQL: self._get_sql_prompt(),
            CodeLanguage.JAVASCRIPT: self._get_javascript_prompt()
        }
    
    def _initialize_templates(self) -> Dict[str, CodeTemplate]:
        """Initialize common code templates for data analysis tasks."""
        templates = {}
        
        # Python EDA Template
        templates["python_eda"] = CodeTemplate(
            name="Exploratory Data Analysis",
            description="Basic EDA with pandas and visualization",
            language=CodeLanguage.PYTHON,
            analysis_type=AnalysisType.EDA,
            template_code="""
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

# Load data
df = pd.read_csv('{data_path}')

# Basic information
print("Dataset Shape:", df.shape)
print("\\nData Types:\\n", df.dtypes)
print("\\nMissing Values:\\n", df.isnull().sum())
print("\\nBasic Statistics:\\n", df.describe())

# Visualizations
plt.figure(figsize=(12, 6))
# Add your specific visualizations here
plt.show()
""",
            parameters=["data_path"],
            required_libraries=["pandas", "numpy", "matplotlib", "seaborn"]
        )
        
        # R EDA Template
        templates["r_eda"] = CodeTemplate(
            name="Exploratory Data Analysis in R",
            description="Basic EDA with tidyverse",
            language=CodeLanguage.R,
            analysis_type=AnalysisType.EDA,
            template_code="""
library(tidyverse)
library(ggplot2)

# Load data
df <- read_csv('{data_path}')

# Basic information
print(paste("Dataset Shape:", nrow(df), "x", ncol(df)))
print("\\nData Types:")
print(sapply(df, class))
print("\\nMissing Values:")
print(colSums(is.na(df)))
print("\\nSummary Statistics:")
print(summary(df))

# Visualizations
# Add your specific visualizations here
""",
            parameters=["data_path"],
            required_libraries=["tidyverse", "ggplot2"]
        )
        
        # SQL Analysis Template
        templates["sql_analysis"] = CodeTemplate(
            name="SQL Data Analysis",
            description="Common SQL analysis queries",
            language=CodeLanguage.SQL,
            analysis_type=AnalysisType.STATISTICAL_ANALYSIS,
            template_code="""
-- Basic data exploration
SELECT 
    COUNT(*) as total_rows,
    COUNT(DISTINCT {id_column}) as unique_ids
FROM {table_name};

-- Column statistics
SELECT 
    {column_name},
    COUNT(*) as count,
    AVG({numeric_column}) as avg_value,
    MIN({numeric_column}) as min_value,
    MAX({numeric_column}) as max_value,
    STDDEV({numeric_column}) as std_dev
FROM {table_name}
GROUP BY {column_name};
""",
            parameters=["id_column", "table_name", "column_name", "numeric_column"],
            required_libraries=[]
        )
        
        return templates
    
    async def generate_code(self, request: CodeGenerationRequest) -> GeneratedCode:
        """Generate data analysis code based on natural language description."""
        try:
            # Check if we have a matching template
            template_key = f"{request.language.value}_{request.analysis_type.value}"
            if template_key in self.code_templates:
                return self._generate_from_template(request, self.code_templates[template_key])
            
            # Otherwise, use LLM to generate custom code
            return await self._generate_with_llm(request)
            
        except Exception as e:
            logger.exception("Code generation failed: %s", e)
            return self._generate_fallback(request)
    
    def _generate_from_template(self, request: CodeGenerationRequest, template: CodeTemplate) -> GeneratedCode:
        """Generate code from a pre-defined template."""
        # Fill in parameters from data context
        code = template.template_code
        if request.data_context:
            for param in template.parameters:
                if param in request.data_context:
                    code = code.replace(f"{{{param}}}", str(request.data_context[param]))
        
        return GeneratedCode(
            code=code,
            language=request.language,
            analysis_type=request.analysis_type,
            explanation=f"Generated {template.name} using {request.language.value} with libraries: {', '.join(template.required_libraries)}",
            libraries_used=template.required_libraries,
            dependencies=template.required_libraries,
            execution_steps=self._get_execution_steps(request.language),
            expected_output="Data analysis results and visualizations",
            confidence_score=0.9,
            generated_at=datetime.now()
        )
    
    async def _generate_with_llm(self, request: CodeGenerationRequest) -> GeneratedCode:
        """Generate custom code using LLM."""
        try:
            provider = get_llm_provider()
            
            # Build the prompt
            prompt = self._build_generation_prompt(request)
            
            llm_request = LLMRequest(
                messages=[
                    LLMMessage(role="system", content=self.language_specific_prompts[request.language]),
                    LLMMessage(role="user", content=prompt)
                ],
                temperature=0.3,  # Lower temperature for code generation
                max_tokens=2000,
            )
            
            response = await provider.generate(llm_request)
            generated_code = response.content
            
            # Parse the response to extract code and explanation
            code, explanation, libraries = self._parse_llm_response(generated_code, request.language)
            
            return GeneratedCode(
                code=code,
                language=request.language,
                analysis_type=request.analysis_type,
                explanation=explanation,
                libraries_used=libraries,
                dependencies=libraries,
                execution_steps=self._get_execution_steps(request.language),
                expected_output="Results based on the specific analysis performed",
                confidence_score=0.75,
                generated_at=datetime.now()
            )
            
        except LLMProviderError as e:
            logger.warning("LLM code generation failed: %s", e)
            return self._generate_fallback(request)
    
    def _build_generation_prompt(self, request: CodeGenerationRequest) -> str:
        """Build the prompt for code generation."""
        prompt = f"""
Generate {request.language.value} code for: {request.description}

Analysis Type: {request.analysis_type.value}
Complexity Level: {request.complexity}

Requirements:
- Include clear comments explaining each step
- {'Include error handling with try-catch blocks' if request.include_error_handling else ''}
- {'Include data visualization code' if request.include_visualization else ''}
- Use best practices and clean code standards
"""
        
        if request.data_context:
            prompt += f"\nData Context: {request.data_context}"
        
        if request.libraries:
            prompt += f"\nPreferred Libraries: {', '.join(request.libraries)}"
        
        prompt += """
Format your response as:
CODE_START
[your code here]
CODE_END

EXPLANATION_START
[your explanation of what the code does]
EXPLANATION_END

LIBRARIES_START
[list of libraries used]
LIBRARIES_END
"""
        return prompt
    
    def _parse_llm_response(self, response: str, language: CodeLanguage) -> tuple[str, str, List[str]]:
        """Parse the LLM response to extract code, explanation, and libraries."""
        # Extract code
        if "CODE_START" in response and "CODE_END" in response:
            code = response.split("CODE_START")[1].split("CODE_END")[0].strip()
        else:
            code = response.strip()
        
        # Extract explanation
        if "EXPLANATION_START" in response and "EXPLANATION_END" in response:
            explanation = response.split("EXPLANATION_START")[1].split("EXPLANATION_END")[0].strip()
        else:
            explanation = "Generated code for the requested analysis."
        
        # Extract libraries
        if "LIBRARIES_START" in response and "LIBRARIES_END" in response:
            libraries_text = response.split("LIBRARIES_START")[1].split("LIBRARIES_END")[0].strip()
            libraries = [lib.strip() for lib in libraries_text.split('\n') if lib.strip()]
        else:
            # Default libraries based on language
            if language == CodeLanguage.PYTHON:
                libraries = ["pandas", "numpy", "matplotlib"]
            elif language == CodeLanguage.R:
                libraries = ["tidyverse", "ggplot2"]
            elif language == CodeLanguage.SQL:
                libraries = []
            else:
                libraries = []
        
        return code, explanation, libraries
    
    def _get_execution_steps(self, language: CodeLanguage) -> List[str]:
        """Get execution steps for the generated code."""
        if language == CodeLanguage.PYTHON:
            return [
                "Install required libraries: pip install [libraries]",
                "Save the code to a .py file",
                "Run with: python filename.py",
                "Or use Jupyter Notebook for interactive analysis"
            ]
        elif language == CodeLanguage.R:
            return [
                "Install required packages: install.packages('[package]')",
                "Save the code to a .R file",
                "Run with: Rscript filename.R",
                "Or use RStudio for interactive analysis"
            ]
        elif language == CodeLanguage.SQL:
            return [
                "Connect to your database",
                "Replace placeholders with your actual table/column names",
                "Execute the query in your SQL client",
                "Review the results and adjust as needed"
            ]
        else:
            return ["Follow the language-specific execution steps"]
    
    def _generate_fallback(self, request: CodeGenerationRequest) -> GeneratedCode:
        """Generate a fallback response when code generation fails."""
        fallback_code = f"# Code generation for {request.description}\n"
        fallback_code += f"# Language: {request.language.value}\n"
        fallback_code += f"# Analysis Type: {request.analysis_type.value}\n\n"
        fallback_code += "# Code generation is currently unavailable.\n"
        fallback_code += "# Please try again later or provide more specific requirements.\n"
        
        return GeneratedCode(
            code=fallback_code,
            language=request.language,
            analysis_type=request.analysis_type,
            explanation="Code generation service is temporarily unavailable. Please try again later.",
            libraries_used=[],
            dependencies=[],
            execution_steps=["Service unavailable - try again later"],
            expected_output="No output due to service unavailability",
            confidence_score=0.0,
            generated_at=datetime.now()
        )
    
    def _get_python_prompt(self) -> str:
        """Get Python-specific system prompt."""
        return """You are an expert Python data scientist. Generate clean, well-documented Python code for data analysis using best practices.

Follow these guidelines:
- Use pandas for data manipulation
- Use numpy for numerical operations
- Use matplotlib/seaborn for visualization
- Use scikit-learn for machine learning
- Include type hints where appropriate
- Add docstrings to functions
- Handle missing values appropriately
- Use meaningful variable names
- Follow PEP 8 style guide"""

    def _get_r_prompt(self) -> str:
        """Get R-specific system prompt."""
        return """You are an expert R data scientist. Generate clean, well-documented R code for data analysis using best practices.

Follow these guidelines:
- Use tidyverse (dplyr, ggplot2, tidyr) for data manipulation
- Use ggplot2 for visualization
- Use caret or tidymodels for machine learning
- Use the pipe operator (%>%) for readable code
- Include comments explaining complex operations
- Handle missing values appropriately
- Use meaningful variable names
- Follow R style conventions"""

    def _get_sql_prompt(self) -> str:
        """Get SQL-specific system prompt."""
        return """You are an expert SQL data analyst. Generate efficient, well-structured SQL queries for data analysis.

Follow these guidelines:
- Use proper table aliases
- Include WHERE clauses for filtering
- Use appropriate JOIN types
- Use window functions when beneficial
- Include comments explaining complex logic
- Optimize for performance
- Handle NULL values appropriately
- Use proper indexing hints when relevant"""

    def _get_javascript_prompt(self) -> str:
        """Get JavaScript-specific system prompt."""
        return """You are an expert JavaScript data analyst. Generate clean, well-documented JavaScript code for data analysis and visualization.

Follow these guidelines:
- Use modern ES6+ syntax
- Use D3.js for complex visualizations
- Use Chart.js for standard charts
- Include proper error handling
- Use meaningful variable names
- Add comments explaining complex logic
- Follow JavaScript best practices"""