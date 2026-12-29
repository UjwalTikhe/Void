from __future__ import annotations
import logging
from fastapi import APIRouter, Depends, HTTPException
from app.engines.visualization import (
    VisualizationService, VisualizationRequest, GeneratedVisualization, 
    ChartType, VisualizationFramework, DashboardConfig
)

logger = logging.getLogger(__name__)

router = APIRouter()

@router.post("/generate", response_model=GeneratedVisualization)
async def generate_visualization(request: VisualizationRequest):
    """Generate visualization code and configuration."""
    try:
        service = VisualizationService()
        result = await service.generate_visualization(request)
        return result
    except Exception as e:
        logger.exception("Visualization generation failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/chart-types")
async def get_chart_types():
    """Get list of supported chart types."""
    return [{"value": chart.value, "label": chart.value.replace('_', ' ').title()} for chart in ChartType]

@router.get("/frameworks")
async def get_frameworks():
    """Get list of supported visualization frameworks."""
    return [{"value": fw.value, "label": fw.value.replace('_', ' ').title()} for fw in VisualizationFramework]

@router.get("/dashboard-templates")
async def get_dashboard_templates():
    """Get list of available dashboard templates."""
    service = VisualizationService()
    templates = service.list_dashboard_templates()
    return [
        {
            "name": template.name,
            "description": template.description,
            "category": template.category,
            "required_fields": template.required_data_fields
        }
        for template in templates
    ]

@router.post("/dashboard/generate", response_model=DashboardConfig)
async def generate_dashboard(description: str, category: str = "general"):
    """Generate a complete dashboard configuration."""
    try:
        service = VisualizationService()
        result = await service.generate_dashboard(description, category)
        return result
    except Exception as e:
        logger.exception("Dashboard generation failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))