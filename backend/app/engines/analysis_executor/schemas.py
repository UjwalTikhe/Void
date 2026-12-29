from pydantic import BaseModel
from typing import List, Optional, Dict, Any, Union
from enum import Enum
from datetime import datetime

class ExecutionStatus(str, Enum):
    """Status of code execution."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"

class ExecutionLanguage(str, Enum):
    """Languages supported for execution."""
    PYTHON = "python"
    R = "r"
    SQL = "sql"

class OutputType(str, Enum):
    """Types of analysis outputs."""
    DATAFRAME = "dataframe"
    VISUALIZATION = "visualization"
    METRICS = "metrics"
    TEXT = "text"
    ERROR = "error"

class DataFrameResult(BaseModel):
    """Result of dataframe operations."""
    data: List[Dict[str, Any]]  # Serialized dataframe
    columns: List[str]
    shape: tuple[int, int]
    dtypes: Dict[str, str]
    head: List[Dict[str, Any]]  # First few rows
    summary_stats: Optional[Dict[str, Any]] = None
    
    def to_pandas(self):
        """Convert back to pandas DataFrame (requires pandas import)."""
        try:
            import pandas as pd
            return pd.DataFrame(self.data)
        except ImportError:
            raise ImportError("pandas is required to convert to DataFrame")

class VisualizationResult(BaseModel):
    """Result of visualization generation."""
    plot_type: str
    plot_data: Dict[str, Any]  # Plot configuration or base64 image
    image_base64: Optional[str] = None  # For static plots
    interactive_config: Optional[Dict[str, Any]] = None  # For interactive plots
    chart_framework: str
    metadata: Optional[Dict[str, Any]] = None

class MetricsResult(BaseModel):
    """Result of metrics calculation."""
    metrics: Dict[str, float]
    metric_names: List[str]
    timestamp: datetime
    context: Optional[Dict[str, Any]] = None

class AnalysisOutput(BaseModel):
    """Output from analysis execution."""
    output_type: OutputType
    dataframe: Optional[DataFrameResult] = None
    visualization: Optional[VisualizationResult] = None
    metrics: Optional[MetricsResult] = None
    text: Optional[str] = None
    error: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

class ExecutionRequest(BaseModel):
    """Request for code execution."""
    code: str
    language: ExecutionLanguage
    timeout: int = 30  # seconds
    environment_vars: Optional[Dict[str, Any]] = None
    input_data: Optional[Dict[str, Any]] = None  # Input dataframes as dict
    requirements: Optional[List[str]] = None  # Required libraries
    sandbox: bool = True  # Run in sandboxed environment

class ExecutionResult(BaseModel):
    """Result of code execution."""
    status: ExecutionStatus
    outputs: List[AnalysisOutput]
    execution_time: float  # seconds
    memory_usage: Optional[int] = None  # MB
    cpu_usage: Optional[float] = None  # percentage
    stdout: Optional[str] = None
    stderr: Optional[str] = None
    error_message: Optional[str] = None
    warnings: List[str] = []
    generated_at: datetime
    
    def get_first_output(self) -> Optional[AnalysisOutput]:
        """Get the first output if available."""
        return self.outputs[0] if self.outputs else None
    
    def get_dataframes(self) -> List[DataFrameResult]:
        """Get all dataframe outputs."""
        return [output.dataframe for output in self.outputs if output.dataframe]
    
    def get_visualizations(self) -> List[VisualizationResult]:
        """Get all visualization outputs."""
        return [output.visualization for output in self.outputs if output.visualization]
    
    def get_metrics(self) -> List[MetricsResult]:
        """Get all metrics outputs."""
        return [output.metrics for output in self.outputs if output.metrics]
    
    def is_successful(self) -> bool:
        """Check if execution was successful."""
        return self.status == ExecutionStatus.COMPLETED and not self.error_message

class AnalysisJob(BaseModel):
    """Analysis job for tracking long-running analyses."""
    job_id: str
    request: ExecutionRequest
    status: ExecutionStatus
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    result: Optional[ExecutionResult] = None
    progress: float = 0.0  # 0.0 to 1.0
    error_message: Optional[str] = None