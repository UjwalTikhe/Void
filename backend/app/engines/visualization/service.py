from __future__ import annotations
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
from .schemas import (
    VisualizationRequest, GeneratedVisualization, ChartType, 
    VisualizationConfig, DashboardConfig, ChartStyle, 
    AxisConfig, DataConfig, VisualizationFramework,
    DashboardTemplate, DashboardLayout
)
from app.llm.factory import get_llm_provider
from app.llm.schemas import LLMRequest, LLMMessage
from app.core.exceptions import LLMProviderError

logger = logging.getLogger(__name__)

class VisualizationService:
    """Service for generating PowerBI-like visualizations and dashboards."""
    
    def __init__(self):
        self.dashboard_templates = self._initialize_dashboard_templates()
        self.chart_recommendations = self._initialize_chart_recommendations()
    
    def _initialize_dashboard_templates(self) -> Dict[str, DashboardTemplate]:
        """Initialize pre-defined dashboard templates."""
        templates = {}
        
        # Sales Dashboard Template
        templates["sales"] = DashboardTemplate(
            name="Sales Performance Dashboard",
            description="Comprehensive sales analytics dashboard",
            category="sales",
            visualizations=[
                VisualizationConfig(
                    chart_type=ChartType.KPI_CARD,
                    title="Total Revenue",
                    data_config=DataConfig(source_type="database", columns=["revenue"]),
                    style=ChartStyle(color_palette=["#2E86AB"])
                ),
                VisualizationConfig(
                    chart_type=ChartType.LINE,
                    title="Revenue Trend",
                    data_config=DataConfig(source_type="database", columns=["date", "revenue"]),
                    x_axis=AxisConfig(title="Date"),
                    y_axis=AxisConfig(title="Revenue"),
                    style=ChartStyle(color_palette=["#2E86AB"])
                ),
                VisualizationConfig(
                    chart_type=ChartType.BAR,
                    title="Sales by Region",
                    data_config=DataConfig(source_type="database", columns=["region", "sales"]),
                    x_axis=AxisConfig(title="Region"),
                    y_axis=AxisConfig(title="Sales"),
                    style=ChartStyle(color_palette=["#A23B72", "#F18F01", "#C73E1D", "#3B1F2B"])
                ),
                VisualizationConfig(
                    chart_type=ChartType.PIE,
                    title="Product Category Distribution",
                    data_config=DataConfig(source_type="database", columns=["category", "sales"]),
                    style=ChartStyle(color_palette=["#2E86AB", "#A23B72", "#F18F01", "#C73E1D"])
                )
            ],
            layout=DashboardLayout(grid_columns=12, grid_rows=8),
            required_data_fields=["date", "revenue", "region", "sales", "category"]
        )
        
        # Marketing Dashboard Template
        templates["marketing"] = DashboardTemplate(
            name="Marketing Analytics Dashboard",
            description="Marketing campaign performance and analytics",
            category="marketing",
            visualizations=[
                VisualizationConfig(
                    chart_type=ChartType.KPI_CARD,
                    title="Campaign ROI",
                    data_config=DataConfig(source_type="database", columns=["roi"]),
                    style=ChartStyle(color_palette=["#16A085"])
                ),
                VisualizationConfig(
                    chart_type=ChartType.FUNNEL,
                    title="Conversion Funnel",
                    data_config=DataConfig(source_type="database", columns=["stage", "users"]),
                    style=ChartStyle(color_palette=["#3498DB", "#2ECC71", "#F39C12", "#E74C3C"])
                ),
                VisualizationConfig(
                    chart_type=ChartType.BAR,
                    title="Channel Performance",
                    data_config=DataConfig(source_type="database", columns=["channel", "conversions"]),
                    x_axis=AxisConfig(title="Channel"),
                    y_axis=AxisConfig(title="Conversions"),
                    style=ChartStyle(color_palette=["#9B59B6", "#3498DB", "#1ABC9C", "#27AE60"])
                )
            ],
            layout=DashboardLayout(grid_columns=12, grid_rows=6),
            required_data_fields=["roi", "stage", "users", "channel", "conversions"]
        )
        
        # Finance Dashboard Template
        templates["finance"] = DashboardTemplate(
            name="Financial Performance Dashboard",
            description="Financial metrics and KPI tracking",
            category="finance",
            visualizations=[
                VisualizationConfig(
                    chart_type=ChartType.KPI_CARD,
                    title="Net Profit Margin",
                    data_config=DataConfig(source_type="database", columns=["profit_margin"]),
                    style=ChartStyle(color_palette=["#27AE60"])
                ),
                VisualizationConfig(
                    chart_type=ChartType.AREA_CHART,
                    title="Revenue vs Expenses",
                    data_config=DataConfig(source_type="database", columns=["date", "revenue", "expenses"]),
                    x_axis=AxisConfig(title="Date"),
                    y_axis=AxisConfig(title="Amount"),
                    style=ChartStyle(color_palette=["#27AE60", "#E74C3C"])
                ),
                VisualizationConfig(
                    chart_type=ChartType.WATERFALL,
                    title="Profit Bridge Analysis",
                    data_config=DataConfig(source_type="database", columns=["category", "value"]),
                    style=ChartStyle(color_palette=["#3498DB", "#2ECC71", "#F39C12", "#E74C3C"])
                )
            ],
            layout=DashboardLayout(grid_columns=12, grid_rows=6),
            required_data_fields=["profit_margin", "date", "revenue", "expenses", "category", "value"]
        )
        
        return templates
    
    def _initialize_chart_recommendations(self) -> Dict[str, List[ChartType]]:
        """Initialize chart type recommendations based on data characteristics."""
        return {
            "comparison": [ChartType.BAR, ChartType.GROUPED_BAR, ChartType.BULLET_CHART],
            "trend": [ChartType.LINE, ChartType.AREA_CHART, ChartType.SPARKLINE],
            "distribution": [ChartType.HISTOGRAM, ChartType.BOX_PLOT, ChartType.VIOLIN_PLOT],
            "composition": [ChartType.PIE, ChartType.TREEMAP, ChartType.STACKED_BAR],
            "relationship": [ChartType.SCATTER, ChartType.HEATMAP, ChartType.BUBBLE_CHART],
            "geospatial": [ChartType.GEO_MAP, ChartType.BUBBLE_MAP],
            "hierarchy": [ChartType.TREEMAP, ChartType.SUNBURST, ChartType.DENDROGRAM],
            "flow": [ChartType.SANKEY, ChartType.CHORD, ChartType.FLOW_MAP],
            "kpi": [ChartType.KPI_CARD, ChartType.GAUGE, ChartType.SPARKLINE],
            "table": [ChartType.TABLE, ChartType.PIVOT_TABLE]
        }
    
    async def generate_visualization(self, request: VisualizationRequest) -> GeneratedVisualization:
        """Generate visualization code and configuration based on description."""
        try:
            # Analyze the request to determine the best chart type
            chart_type = request.preferred_chart_type or self._recommend_chart_type(request.description)
            
            # Generate visualization configuration
            config = self._generate_config(request, chart_type)
            
            # Generate visualization code
            code = await self._generate_visualization_code(config, request.framework)
            
            # Generate explanation
            explanation = self._generate_explanation(config, request.description)
            
            # Determine data requirements
            data_requirements = self._determine_data_requirements(config)
            
            # Get customization options
            customization_options = self._get_customization_options(chart_type)
            
            # Get alternative chart types
            alternatives = self._get_alternative_charts(chart_type)
            
            return GeneratedVisualization(
                config=config,
                code=code,
                framework=request.framework,
                explanation=explanation,
                data_requirements=data_requirements,
                customization_options=customization_options,
                alternatives=alternatives,
                confidence_score=0.85,
                generated_at=datetime.now()
            )
            
        except Exception as e:
            logger.exception("Visualization generation failed: %s", e)
            return self._generate_fallback_visualization(request)
    
    def _recommend_chart_type(self, description: str) -> ChartType:
        """Recommend the best chart type based on description."""
        description_lower = description.lower()
        
        # Keywords for different analysis types
        keywords = {
            "comparison": ["compare", "difference", "versus", "vs", "ranking", "top"],
            "trend": ["trend", "over time", "time series", "change", "growth", "decline"],
            "distribution": ["distribution", "spread", "range", "variability", "histogram"],
            "composition": ["composition", "breakdown", "parts of whole", "percentage", "share"],
            "relationship": ["relationship", "correlation", "scatter", "association", "pattern"],
            "geospatial": ["map", "geographic", "location", "region", "spatial"],
            "hierarchy": ["hierarchy", "tree", "nested", "levels", "structure"],
            "flow": ["flow", "journey", "path", "sequence", "sankey"],
            "kpi": ["kpi", "metric", "performance", "indicator", "gauge"],
            "table": ["table", "data", "rows", "columns", "tabular"]
        }
        
        # Find the best match
        best_match = "comparison"  # default
        max_matches = 0
        
        for analysis_type, words in keywords.items():
            matches = sum(1 for word in words if word in description_lower)
            if matches > max_matches:
                max_matches = matches
                best_match = analysis_type
        
        # Get recommended chart types
        recommended_charts = self.chart_recommendations.get(best_match, [ChartType.BAR])
        return recommended_charts[0] if recommended_charts else ChartType.BAR
    
    def _generate_config(self, request: VisualizationRequest, chart_type: ChartType) -> VisualizationConfig:
        """Generate visualization configuration."""
        # Extract data information
        data_info = request.data_info or {}
        
        # Create data config
        data_config = DataConfig(
            source_type=data_info.get("source_type", "csv"),
            file_path=data_info.get("file_path"),
            columns=data_info.get("columns", []),
            filters=data_info.get("filters"),
            aggregations=data_info.get("aggregations")
        )
        
        # Create style config
        style_config = ChartStyle(
            color_palette=request.styling_preferences.get("color_palette") if request.styling_preferences else None,
            theme=request.styling_preferences.get("theme", "default") if request.styling_preferences else "default",
            interactive=request.include_interactive
        )
        
        return VisualizationConfig(
            chart_type=chart_type,
            title=data_info.get("title", "Generated Visualization"),
            description=request.description,
            data_config=data_config,
            style=style_config,
            framework=request.framework
        )
    
    async def _generate_visualization_code(self, config: VisualizationConfig, framework: VisualizationFramework) -> str:
        """Generate visualization code based on framework."""
        try:
            provider = get_llm_provider()
            
            # Build framework-specific prompt
            prompt = self._build_visualization_prompt(config, framework)
            
            llm_request = LLMRequest(
                messages=[
                    LLMMessage(role="system", content=self._get_framework_prompt(framework)),
                    LLMMessage(role="user", content=prompt)
                ],
                temperature=0.3,
                max_tokens=1500,
            )
            
            response = await provider.generate(llm_request)
            return response.content
            
        except LLMProviderError as e:
            logger.warning("Visualization code generation failed: %s", e)
            return self._get_fallback_code(config, framework)
    
    def _build_visualization_prompt(self, config: VisualizationConfig, framework: VisualizationFramework) -> str:
        """Build prompt for visualization code generation."""
        prompt = f"""
Generate {framework.value} code for a {config.chart_type.value} chart.

Chart Details:
- Title: {config.title}
- Description: {config.description}
- Data Source: {config.data_config.source_type}
- Columns: {', '.join(config.data_config.columns) if config.data_config.columns else 'Not specified'}
- Interactive: {config.style.interactive}

Requirements:
- Generate clean, well-documented code
- Include data loading (placeholder for actual data)
- Add appropriate styling and labels
- Include error handling
- Make it production-ready
"""
        
        if config.data_config.aggregations:
            prompt += f"\nAggregations: {config.data_config.aggregations}"
        
        return prompt
    
    def _get_framework_prompt(self, framework: VisualizationFramework) -> str:
        """Get framework-specific system prompt."""
        prompts = {
            VisualizationFramework.PLOTLY: """You are an expert in creating interactive Plotly visualizations. Generate clean, well-documented Plotly code following best practices.""",
            VisualizationFramework.MATPLOTLIB: """You are an expert in creating matplotlib visualizations. Generate clean, well-documented matplotlib code following best practices.""",
            VisualizationFramework.SEABORN: """You are an expert in creating seaborn statistical visualizations. Generate clean, well-documented seaborn code following best practices.""",
            VisualizationFramework.BOKEH: """You are an expert in creating Bokeh interactive visualizations. Generate clean, well-documented Bokeh code following best practices.""",
            VisualizationFramework.D3_JS: """You are an expert in creating D3.js visualizations. Generate clean, well-documented D3.js code following best practices.""",
            VisualizationFramework.CHART_JS: """You are an expert in creating Chart.js visualizations. Generate clean, well-documented Chart.js code following best practices."""
        }
        return prompts.get(framework, prompts[VisualizationFramework.PLOTLY])
    
    def _get_fallback_code(self, config: VisualizationConfig, framework: VisualizationFramework) -> str:
        """Get fallback code when generation fails."""
        if framework == VisualizationFramework.PLOTLY:
            return f"""
import plotly.express as px
import pandas as pd

# Load your data
# df = pd.read_csv('{config.data_config.file_path or 'data.csv'}')

# Create {config.chart_type.value} chart
# fig = px.{config.chart_type.value}(df, title='{config.title}')
# fig.show()

print("Plotly visualization code - replace with your actual data loading")
"""
        else:
            return f"# {framework.value} visualization code for {config.chart_type.value}\n# Code generation temporarily unavailable"
    
    def _generate_explanation(self, config: VisualizationConfig, description: str) -> str:
        """Generate explanation of the visualization."""
        explanation = f"""
This {config.chart_type.value} visualization is designed to {description or 'display the data'}.

Key Features:
- Chart Type: {config.chart_type.value}
- Framework: {config.framework.value}
- Interactivity: {'Enabled' if config.style.interactive else 'Disabled'}
- Data Source: {config.data_config.source_type}

The visualization is configured to handle the specified data columns and provide clear insights into the data patterns.
"""
        return explanation
    
    def _determine_data_requirements(self, config: VisualizationConfig) -> List[str]:
        """Determine required data fields for the visualization."""
        requirements = []
        
        # Basic requirements based on chart type
        if config.chart_type in [ChartType.LINE, ChartType.AREA_CHART, ChartType.SCATTER]:
            requirements.extend(["date/time column", "numeric value column"])
        elif config.chart_type in [ChartType.BAR, ChartType.PIE]:
            requirements.extend(["category column", "numeric value column"])
        elif config.chart_type in [ChartType.HEATMAP]:
            requirements.extend(["x-axis column", "y-axis column", "value column"])
        elif config.chart_type in [ChartType.GEO_MAP]:
            requirements.extend(["location/coordinates", "value column"])
        
        # Add specific column requirements
        if config.data_config.columns:
            requirements.extend([f"Column: {col}" for col in config.data_config.columns])
        
        return requirements
    
    def _get_customization_options(self, chart_type: ChartType) -> List[str]:
        """Get available customization options for the chart type."""
        common_options = [
            "Color palette customization",
            "Font and text styling",
            "Axis labels and titles",
            "Legend positioning",
            "Chart dimensions",
            "Tooltip configuration"
        ]
        
        chart_specific = {
            ChartType.LINE: ["Line style (solid, dashed, dotted)", "Marker style", "Fill area"],
            ChartType.BAR: ["Bar orientation (horizontal/vertical)", "Bar width", "Grouping"],
            ChartType.SCATTER: ["Marker size and style", "Trend lines", "Clustering"],
            ChartType.HEATMAP: ["Color scale", "Value range", "Label formatting"],
            ChartType.PIE: ["Slice explosion", "Donut mode", "Label position"]
        }
        
        return common_options + chart_specific.get(chart_type, [])
    
    def _get_alternative_charts(self, chart_type: ChartType) -> List[ChartType]:
        """Get alternative chart types for the same analysis."""
        alternatives = {
            ChartType.BAR: [ChartType.LINE, ChartType.SCATTER, ChartType.BULLET_CHART],
            ChartType.LINE: [ChartType.AREA_CHART, ChartType.SCATTER, ChartType.SPARKLINE],
            ChartType.PIE: [ChartType.TREEMAP, ChartType.STACKED_BAR, ChartType.SUNBURST],
            ChartType.SCATTER: [ChartType.BUBBLE_CHART, ChartType.HEATMAP, ChartType.LINE],
            ChartType.HEATMAP: [ChartType.TREEMAP, ChartType.SCATTER, ChartType.BAR]
        }
        return alternatives.get(chart_type, [])
    
    def _generate_fallback_visualization(self, request: VisualizationRequest) -> GeneratedVisualization:
        """Generate fallback visualization when generation fails."""
        config = VisualizationConfig(
            chart_type=ChartType.BAR,
            title="Fallback Visualization",
            description=request.description,
            data_config=DataConfig(source_type="csv"),
            style=ChartStyle(),
            framework=request.framework
        )
        
        return GeneratedVisualization(
            config=config,
            code=f"# Visualization generation temporarily unavailable\n# Request: {request.description}",
            framework=request.framework,
            explanation="Visualization service is temporarily unavailable. Please try again later.",
            data_requirements=["Data columns"],
            customization_options=["Basic styling"],
            alternatives=[ChartType.LINE, ChartType.SCATTER],
            confidence_score=0.0,
            generated_at=datetime.now()
        )
    
    def get_dashboard_template(self, template_name: str) -> Optional[DashboardTemplate]:
        """Get a pre-defined dashboard template."""
        return self.dashboard_templates.get(template_name)
    
    def list_dashboard_templates(self) -> List[DashboardTemplate]:
        """List all available dashboard templates."""
        return list(self.dashboard_templates.values())
    
    async def generate_dashboard(self, description: str, category: str = "general") -> DashboardConfig:
        """Generate a complete dashboard configuration."""
        try:
            # Try to find a matching template
            template = self.dashboard_templates.get(category.lower())
            
            if template:
                # Customize template based on description
                return self._customize_template(template, description)
            else:
                # Generate custom dashboard
                return await self._generate_custom_dashboard(description)
                
        except Exception as e:
            logger.exception("Dashboard generation failed: %s", e)
            return self._generate_fallback_dashboard(description)
    
    def _customize_template(self, template: DashboardTemplate, description: str) -> DashboardConfig:
        """Customize a template based on user description."""
        # In a real implementation, this would use NLP to understand
        # what customizations are needed
        
        return DashboardConfig(
            title=f"{template.name} - Customized",
            description=f"{template.description}. {description}",
            visualizations=template.visualizations,
            layout=template.layout,
            required_data_fields=template.required_data_fields
        )
    
    async def _generate_custom_dashboard(self, description: str) -> DashboardConfig:
        """Generate a custom dashboard configuration."""
        # Use LLM to understand dashboard requirements
        try:
            provider = get_llm_provider()
            
            prompt = f"""
Design a dashboard based on this description: {description}

Specify:
1. Dashboard title and purpose
2. Required visualizations (chart types, data requirements)
3. Layout arrangement
4. Key metrics to display
5. Interactivity requirements

Format as JSON with these fields.
"""
            
            llm_request = LLMRequest(
                messages=[
                    LLMMessage(role="system", content="You are an expert BI dashboard designer."),
                    LLMMessage(role="user", content=prompt)
                ],
                temperature=0.5,
                max_tokens=1500,
            )
            
            response = await provider.generate(llm_request)
            
            # Parse the response and create dashboard config
            # For now, return a basic configuration
            return DashboardConfig(
                title="Custom Dashboard",
                description=description,
                visualizations=[
                    VisualizationConfig(
                        chart_type=ChartType.KPI_CARD,
                        title="Key Metric",
                        data_config=DataConfig(source_type="database")
                    )
                ],
                layout=DashboardLayout()
            )
            
        except LLMProviderError as e:
            logger.warning("Custom dashboard generation failed: %s", e)
            return self._generate_fallback_dashboard(description)
    
    def _generate_fallback_dashboard(self, description: str) -> DashboardConfig:
        """Generate fallback dashboard configuration."""
        return DashboardConfig(
            title="Basic Dashboard",
            description=f"Dashboard for: {description}",
            visualizations=[
                VisualizationConfig(
                    chart_type=ChartType.KPI_CARD,
                    title="Metric 1",
                    data_config=DataConfig(source_type="database")
                ),
                VisualizationConfig(
                    chart_type=ChartType.BAR,
                    title="Chart 1",
                    data_config=DataConfig(source_type="database")
                )
            ],
            layout=DashboardLayout()
        )