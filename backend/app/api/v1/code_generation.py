from __future__ import annotations
import logging
from fastapi import APIRouter, Depends, HTTPException
from app.engines.code_generator import (
    CodeGeneratorService, CodeGenerationRequest, GeneratedCode, 
    CodeLanguage, AnalysisType
)

logger = logging.getLogger(__name__)

router = APIRouter()

@router.post("/generate", response_model=GeneratedCode)
async def generate_code(request: CodeGenerationRequest):
    """Generate data analysis code based on natural language description."""
    try:
        service = CodeGeneratorService()
        result = await service.generate_code(request)
        return result
    except Exception as e:
        logger.exception("Code generation failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/languages")
async def get_supported_languages():
    """Get list of supported programming languages."""
    return [{"value": lang.value, "label": lang.value.title()} for lang in CodeLanguage]

@router.get("/analysis-types")
async def get_analysis_types():
    """Get list of supported analysis types."""
    return [{"value": atype.value, "label": atype.value.replace('_', ' ').title()} for atype in AnalysisType]