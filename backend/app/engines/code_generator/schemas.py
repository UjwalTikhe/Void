from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from enum import Enum
from datetime import datetime

class CodeLanguage(str, Enum):
    PYTHON = "python"
    R = "r"
    SQL = "sql"
    JAVASCRIPT = "javascript"

class AnalysisType(str, Enum):
    EDA = "exploratory_data_analysis"
    DATA_CLEANING = "data_cleaning"
    FEATURE_ENGINEERING = "feature_engineering"
    MODEL_TRAINING = "model_training"
    MODEL_EVALUATION = "model_evaluation"
    VISUALIZATION = "visualization"
    STATISTICAL_ANALYSIS = "statistical_analysis"
    DATA_TRANSFORMATION = "data_transformation"

class CodeGenerationRequest(BaseModel):
    """Request for code generation."""
    description: str  # Natural language description of what code to generate
    language: CodeLanguage
    analysis_type: AnalysisType
    data_context: Optional[Dict[str, Any]] = None  # Information about the data
    libraries: Optional[List[str]] = None  # Preferred libraries
    complexity: str = "intermediate"  # beginner, intermediate, advanced
    include_comments: bool = True
    include_error_handling: bool = True
    include_visualization: bool = False

class GeneratedCode(BaseModel):
    """Generated code response."""
    code: str
    language: CodeLanguage
    analysis_type: AnalysisType
    explanation: str
    libraries_used: List[str]
    dependencies: List[str]  # pip install commands
    execution_steps: List[str]  # How to run the code
    expected_output: str  # Description of expected results
    alternative_approaches: List[str] = []
    confidence_score: float
    generated_at: datetime
    
    def get_installation_commands(self) -> List[str]:
        """Get installation commands for the generated code."""
        commands = []
        if self.language == CodeLanguage.PYTHON:
            for lib in self.dependencies:
                commands.append(f"pip install {lib}")
        elif self.language == CodeLanguage.R:
            for lib in self.dependencies:
                commands.append(f"install.packages('{lib}')")
        return commands

class CodeTemplate(BaseModel):
    """Template for common data analysis tasks."""
    name: str
    description: str
    language: CodeLanguage
    analysis_type: AnalysisType
    template_code: str
    parameters: List[str]  # Parameters that need to be filled in
    required_libraries: List[str]
