from __future__ import annotations
import logging
import asyncio
import uuid
from typing import List, Optional, Dict, Any
from datetime import datetime
from app.agents.sandbox import run_python
from app.agents.sql import run_sql
from .schemas import (
    ExecutionRequest, ExecutionResult, ExecutionStatus,
    AnalysisOutput, DataFrameResult, VisualizationResult, MetricsResult,
    OutputType, ExecutionLanguage, AnalysisJob
)

logger = logging.getLogger(__name__)

class AnalysisExecutorService:
    """Service for executing data analysis code safely."""
    
    def __init__(self):
        self.active_jobs: Dict[str, AnalysisJob] = {}
        self.job_results: Dict[str, ExecutionResult] = {}
    
    async def execute_code(self, request: ExecutionRequest) -> ExecutionResult:
        """Execute data analysis code and return results."""
        job_id = str(uuid.uuid4())
        
        # Create job tracking
        job = AnalysisJob(
            job_id=job_id,
            request=request,
            status=ExecutionStatus.PENDING,
            created_at=datetime.now()
        )
        self.active_jobs[job_id] = job
        
        try:
            # Update status to running
            job.status = ExecutionStatus.RUNNING
            job.started_at = datetime.now()
            
            # Execute based on language
            if request.language == ExecutionLanguage.PYTHON:
                result = await self._execute_python(request)
            elif request.language == ExecutionLanguage.R:
                result = await self._execute_r(request)
            elif request.language == ExecutionLanguage.SQL:
                result = await self._execute_sql(request)
            else:
                raise ValueError(f"Unsupported language: {request.language}")
            
            # Update job status
            job.status = ExecutionStatus.COMPLETED
            job.completed_at = datetime.now()
            job.result = result
            job.progress = 1.0
            
            # Store result
            self.job_results[job_id] = result
            
            return result
            
        except Exception as e:
            logger.exception("Code execution failed: %s", e)
            
            # Update job status to failed
            job.status = ExecutionStatus.FAILED
            job.completed_at = datetime.now()
            job.error_message = str(e)
            job.progress = 0.0
            
            return ExecutionResult(
                status=ExecutionStatus.FAILED,
                outputs=[],
                execution_time=0.0,
                error_message=str(e),
                generated_at=datetime.now()
            )
        
        finally:
            # Clean up old jobs
            self._cleanup_old_jobs()
    
    async def _execute_python(self, request: ExecutionRequest) -> ExecutionResult:
        """Runs the code in a separate throwaway interpreter; see app/agents/sandbox.py."""
        dataset_path = (request.input_data or {}).get("dataset_path")
        if not isinstance(dataset_path, str):
            dataset_path = None

        outcome = await run_python(request.code, dataset_path=dataset_path, timeout=request.timeout)

        outputs = []
        for frame in outcome.dataframes:
            outputs.append(
                AnalysisOutput(
                    output_type=OutputType.DATAFRAME,
                    dataframe=DataFrameResult(
                        data=frame["head"],
                        columns=frame["columns"],
                        shape=tuple(frame["shape"]),
                        dtypes=frame["dtypes"],
                        head=frame["head"],
                        summary_stats=None,
                    ),
                    metadata={"variable_name": frame["name"]},
                )
            )
        if outcome.stdout.strip():
            outputs.append(AnalysisOutput(output_type=OutputType.TEXT, text=outcome.stdout))

        if outcome.timed_out:
            status = ExecutionStatus.TIMEOUT
        else:
            status = ExecutionStatus.COMPLETED if outcome.ok else ExecutionStatus.FAILED

        return ExecutionResult(
            status=status,
            outputs=outputs,
            execution_time=outcome.seconds,
            stdout=outcome.stdout,
            stderr=outcome.stderr,
            error_message=outcome.error,
            generated_at=datetime.now(),
        )

    async def _execute_r(self, request: ExecutionRequest) -> ExecutionResult:
        """No R interpreter is wired up in this build, so this says so instead of pretending."""
        return ExecutionResult(
            status=ExecutionStatus.FAILED,
            outputs=[],
            execution_time=0.0,
            error_message="R execution is not available in this build. Ask for the same analysis in Python instead.",
            generated_at=datetime.now(),
        )

    async def _execute_sql(self, request: ExecutionRequest) -> ExecutionResult:
        """One read-only SELECT over the attached dataset, in a separate process."""
        dataset_path = (request.input_data or {}).get("dataset_path")
        if not isinstance(dataset_path, str):
            dataset_path = None

        outcome = await run_sql(request.code, dataset_path=dataset_path, timeout=request.timeout)

        outputs = []
        if outcome.ok:
            outputs.append(
                AnalysisOutput(
                    output_type=OutputType.DATAFRAME,
                    dataframe=DataFrameResult(
                        data=outcome.rows,
                        columns=outcome.columns,
                        shape=(outcome.row_count, len(outcome.columns)),
                        dtypes={},
                        head=outcome.rows,
                        summary_stats=None,
                    ),
                    metadata={"truncated": outcome.truncated},
                )
            )

        if outcome.timed_out:
            status = ExecutionStatus.TIMEOUT
        else:
            status = ExecutionStatus.COMPLETED if outcome.ok else ExecutionStatus.FAILED

        return ExecutionResult(
            status=status,
            outputs=outputs,
            execution_time=outcome.seconds,
            error_message=outcome.error,
            generated_at=datetime.now(),
        )
    
    async def execute_async_job(self, request: ExecutionRequest) -> str:
        """Execute code as an async job and return job ID."""
        job_id = str(uuid.uuid4())
        
        # Create job
        job = AnalysisJob(
            job_id=job_id,
            request=request,
            status=ExecutionStatus.PENDING,
            created_at=datetime.now()
        )
        self.active_jobs[job_id] = job
        
        # Start execution in background
        asyncio.create_task(self._execute_job_background(job_id))
        
        return job_id
    
    async def _execute_job_background(self, job_id: str):
        """Execute job in background."""
        job = self.active_jobs.get(job_id)
        if not job:
            return
        
        try:
            result = await self.execute_code(job.request)
            job.result = result
            job.status = result.status
            job.completed_at = datetime.now()
            job.progress = 1.0
            
        except Exception as e:
            logger.exception("Background job execution failed: %s", e)
            job.status = ExecutionStatus.FAILED
            job.error_message = str(e)
            job.completed_at = datetime.now()
    
    def get_job_status(self, job_id: str) -> Optional[AnalysisJob]:
        """Get status of an async job."""
        return self.active_jobs.get(job_id)
    
    def get_job_result(self, job_id: str) -> Optional[ExecutionResult]:
        """Get result of a completed job."""
        job = self.active_jobs.get(job_id)
        if job and job.result:
            return job.result
        return self.job_results.get(job_id)
    
    def _cleanup_old_jobs(self):
        """Clean up old completed jobs."""
        cutoff_time = datetime.now().timestamp() - 3600  # 1 hour ago
        
        jobs_to_remove = []
        for job_id, job in self.active_jobs.items():
            if job.completed_at and job.completed_at.timestamp() < cutoff_time:
                jobs_to_remove.append(job_id)
        
        for job_id in jobs_to_remove:
            del self.active_jobs[job_id]
            if job_id in self.job_results:
                del self.job_results[job_id]
    
    async def validate_code(self, code: str, language: ExecutionLanguage) -> Dict[str, Any]:
        """Validate code before execution."""
        validation_result = {
            "is_valid": True,
            "errors": [],
            "warnings": [],
            "suggestions": []
        }
        
        try:
            if language == ExecutionLanguage.PYTHON:
                # Basic Python syntax validation
                import ast
                try:
                    ast.parse(code)
                except SyntaxError as e:
                    validation_result["is_valid"] = False
                    validation_result["errors"].append(f"Syntax error: {e}")
                
                # Check for common security issues
                dangerous_imports = ["os.system", "subprocess", "eval", "exec"]
                for dangerous in dangerous_imports:
                    if dangerous in code:
                        validation_result["warnings"].append(f"Potentially dangerous code: {dangerous}")
                
            elif language == ExecutionLanguage.SQL:
                # Basic SQL validation
                if not code.strip().lower().startswith(("select", "insert", "update", "delete", "create", "alter", "drop")):
                    validation_result["warnings"].append("SQL doesn't start with a standard SQL keyword")
                
                # Check for common SQL injection patterns
                dangerous_patterns = [";", "--", "/*", "*/"]
                for pattern in dangerous_patterns:
                    if pattern in code:
                        validation_result["warnings"].append(f"Potentially dangerous SQL pattern: {pattern}")
            
        except Exception as e:
            validation_result["is_valid"] = False
            validation_result["errors"].append(f"Validation error: {e}")
        
        return validation_result