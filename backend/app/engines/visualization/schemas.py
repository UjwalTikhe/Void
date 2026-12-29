from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from enum import Enum
from datetime import datetime

class ChartType(str, Enum):
    """Types of visualizations supported."""
    BAR = "bar"
    LINE = "line"
    PIE = "pie"
    SCATTER = "scatter"
    HISTOGRAM = "histogram"
    BOX_PLOT = "box_plot"
    VIOLIN_PLOT = "violin_plot"
    HEATMAP = "heatmap"
    TREEMAP = "treemap"
    SUNBURST = "sunburst"
    RADAR = "radar"
    PARALLEL_COORDINATES = "parallel_coordinates"
    SANKEY = "sankey"
    CHORD = "chord"
    GEO_MAP = "geo_map"
    BUBBLE_CHART = "bubble_chart"
    AREA_CHART = "area_chart"
    CANDLESTICK = "candlestick"
    FUNNEL = "funnel"
    GAUGE = "gauge"
    TABLE = "table"
    KPI_CARD = "kpi_card"
    SPARKLINE = "sparkline"
    BULLET_CHART = "bullet_chart"
    WATERFALL = "waterfall"
    GROUPED_BAR = "grouped_bar"
    STACKED_BAR = "stacked_bar"
    BUBBLE_MAP = "bubble_map"
    DENDROGRAM = "dendrogram"
    FLOW_MAP = "flow_map"
    PIVOT_TABLE = "pivot_table"

class VisualizationFramework(str, Enum):
    """Visualization frameworks/libraries."""
    PLOTLY = "plotly"
    MATPLOTLIB = "matplotlib"
    SEABORN = "seaborn"
    BOKEH = "bokeh"
    ALTAR = "altair"
    D3_JS = "d3_js"
    CHART_JS = "chart_js"
    POWERBI = "powerbi"
    TABLEAU = "tableau"

class ChartStyle(BaseModel):
    """Styling configuration for charts."""
    color_palette: Optional[List[str]] = None
    theme: str = "default"  # default, dark, minimal, corporate
    font_family: str = "Arial"
    font_size: int = 12
    show_grid: bool = True
    show_legend: bool = True
    interactive: bool = True
    animation: bool = True
    width: Optional[int] = None
    height: Optional[int] = None

class AxisConfig(BaseModel):
    """Configuration for chart axes."""
    title: Optional[str] = None
    label: Optional[str] = None
    scale: str = "linear"  # linear, log, symlog
    reverse: bool = False
    show_labels: bool = True
    tick_format: Optional[str] = None

class DataConfig(BaseModel):
    """Configuration for data source."""
    source_type: str  # csv, json, database, api
    connection_string: Optional[str] = None
    query: Optional[str] = None
    file_path: Optional[str] = None
    columns: List[str] = []
    filters: Optional[Dict[str, Any]] = None
    aggregations: Optional[Dict[str, str]] = None  # {"column": "sum/avg/count"}

class VisualizationConfig(BaseModel):
    """Complete configuration for a single visualization."""
    chart_type: ChartType
    title: str
    description: Optional[str] = None
    data_config: DataConfig
    x_axis: Optional[AxisConfig] = None
    y_axis: Optional[AxisConfig] = None
    color_axis: Optional[str] = None  # Column for color grouping
    size_axis: Optional[str] = None  # Column for size variation
    style: ChartStyle = ChartStyle()
    framework: VisualizationFramework = VisualizationFramework.PLOTLY
    custom_options: Optional[Dict[str, Any]] = None

class DashboardLayout(BaseModel):
    """Layout configuration for dashboards."""
    grid_columns: int = 12
    grid_rows: int = 8
    layout_type: str = "grid"  # grid, freeform, tabs
    auto_arrange: bool = True
    responsive: bool = True

class DashboardConfig(BaseModel):
    """Complete configuration for a dashboard."""
    title: str
    description: Optional[str] = None
    visualizations: List[VisualizationConfig]
    layout: DashboardLayout = DashboardLayout()
    filters: Optional[List[Dict[str, Any]]] = None
    interactions: Optional[List[Dict[str, Any]]] = None  # Cross-filtering, drill-down
    refresh_interval: Optional[int] = None  # Seconds
    theme: str = "default"

class VisualizationRequest(BaseModel):
    """Request for visualization generation."""
    description: str  # Natural language description
    data_info: Optional[Dict[str, Any]] = None  # Information about the data
    preferred_chart_type: Optional[ChartType] = None
    framework: VisualizationFramework = VisualizationFramework.PLOTLY
    include_code: bool = True
    include_interactive: bool = True
    styling_preferences: Optional[Dict[str, Any]] = None

class GeneratedVisualization(BaseModel):
    """Generated visualization response."""
    config: VisualizationConfig
    code: str  # Code to generate the visualization
    framework: VisualizationFramework
    explanation: str
    data_requirements: List[str]  # Required columns/data structure
    customization_options: List[str]  # Available customization options
    alternatives: List[ChartType]  # Alternative chart types
    confidence_score: float
    generated_at: datetime
    
    def get_html_output(self) -> str:
        """Get HTML representation for web display."""
        if self.framework == VisualizationFramework.PLOTLY:
            return f"<!-- Plotly visualization would be rendered here -->\n{self.code}"
        elif self.framework == VisualizationFramework.D3_JS:
            return f"<!-- D3.js visualization would be rendered here -->\n{self.code}"
        else:
            return f"<!-- {self.framework.value} visualization -->\n{self.code}"

class DashboardTemplate(BaseModel):
    """Pre-defined dashboard templates."""
    name: str
    description: str
    category: str  # sales, marketing, finance, operations, hr
    visualizations: List[VisualizationConfig]
    layout: DashboardLayout
    required_data_fields: List[str]