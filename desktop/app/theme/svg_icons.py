"""
SVG Icon Generator
Creates professional SVG icons with black color scheme
"""

from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QPen, QBrush, QPainterPath, QFont
from PyQt6.QtCore import Qt, QSize, QRectF, QPointF
from pathlib import Path


class SVGIconGenerator:
    """Generates professional SVG icons with black color scheme"""
    
    def __init__(self):
        self.icon_size = QSize(24, 24)
        self.stroke_color = "#000000"
        self.stroke_width = 2
        self.fill_color = "none"
    
    def create_folder_icon(self) -> str:
        """Create a folder icon SVG"""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{self.stroke_color}" stroke-width="{self.stroke_width}" stroke-linecap="round" stroke-linejoin="round">
            <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"></path>
        </svg>"""
        return svg
    
    def create_file_icon(self) -> str:
        """Create a file icon SVG"""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{self.stroke_color}" stroke-width="{self.stroke_width}" stroke-linecap="round" stroke-linejoin="round">
            <path d="M13 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"></path>
            <polyline points="13 2 13 9 20 9"></polyline>
        </svg>"""
        return svg
    
    def create_home_icon(self) -> str:
        """Create a home icon SVG"""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{self.stroke_color}" stroke-width="{self.stroke_width}" stroke-linecap="round" stroke-linejoin="round">
            <path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"></path>
            <polyline points="9 22 9 12 15 12 15 22"></polyline>
        </svg>"""
        return svg
    
    def create_plus_icon(self) -> str:
        """Create a plus/add icon SVG"""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{self.stroke_color}" stroke-width="{self.stroke_width}" stroke-linecap="round" stroke-linejoin="round">
            <line x1="12" y1="5" x2="12" y2="19"></line>
            <line x1="5" y1="12" x2="19" y2="12"></line>
        </svg>"""
        return svg
    
    def create_search_icon(self) -> str:
        """Create a search icon SVG"""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{self.stroke_color}" stroke-width="{self.stroke_width}" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="11" cy="11" r="8"></circle>
            <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
        </svg>"""
        return svg
    
    def create_settings_icon(self) -> str:
        """Create a settings icon SVG"""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{self.stroke_color}" stroke-width="{self.stroke_width}" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="3"></circle>
            <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path>
        </svg>"""
        return svg
    
    def create_play_icon(self) -> str:
        """Create a play icon SVG"""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{self.stroke_color}" stroke-width="{self.stroke_width}" stroke-linecap="round" stroke-linejoin="round">
            <polygon points="5 3 19 12 5 21 5 3"></polygon>
        </svg>"""
        return svg
    
    def create_chart_icon(self) -> str:
        """Create a chart icon SVG"""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{self.stroke_color}" stroke-width="{self.stroke_width}" stroke-linecap="round" stroke-linejoin="round">
            <line x1="18" y1="20" x2="18" y2="10"></line>
            <line x1="12" y1="20" x2="12" y2="4"></line>
            <line x1="6" y1="20" x2="6" y2="14"></line>
        </svg>"""
        return svg
    
    def create_database_icon(self) -> str:
        """Create a database icon SVG"""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{self.stroke_color}" stroke-width="{self.stroke_width}" stroke-linecap="round" stroke-linejoin="round">
            <ellipse cx="12" cy="5" rx="9" ry="3"></ellipse>
            <path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"></path>
            <path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"></path>
        </svg>"""
        return svg
    
    def create_user_icon(self) -> str:
        """Create a user icon SVG"""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{self.stroke_color}" stroke-width="{self.stroke_width}" stroke-linecap="round" stroke-linejoin="round">
            <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
            <circle cx="12" cy="7" r="4"></circle>
        </svg>"""
        return svg
    
    def create_message_icon(self) -> str:
        """Create a message/chat icon SVG"""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{self.stroke_color}" stroke-width="{self.stroke_width}" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
        </svg>"""
        return svg
    
    def create_help_icon(self) -> str:
        """Create a help icon SVG"""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{self.stroke_color}" stroke-width="{self.stroke_width}" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="10"></circle>
            <path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"></path>
            <line x1="12" y1="17" x2="12.01" y2="17"></line>
        </svg>"""
        return svg
    
    def create_book_icon(self) -> str:
        """Create a book icon SVG"""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{self.stroke_color}" stroke-width="{self.stroke_width}" stroke-linecap="round" stroke-linejoin="round">
            <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"></path>
            <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"></path>
        </svg>"""
        return svg
    
    def create_rocket_icon(self) -> str:
        """Create a rocket icon SVG"""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{self.stroke_color}" stroke-width="{self.stroke_width}" stroke-linecap="round" stroke-linejoin="round">
            <path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z"></path>
            <path d="M12 15l-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z"></path>
            <path d="M9 12H4s.55-3.03 2-4c1.62-1.08 5 0 5 0"></path>
            <path d="M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5"></path>
        </svg>"""
        return svg
    
    def create_upload_icon(self) -> str:
        """Create an upload icon SVG"""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{self.stroke_color}" stroke-width="{self.stroke_width}" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
            <polyline points="17 8 12 3 7 8"></polyline>
            <line x1="12" y1="3" x2="12" y2="15"></line>
        </svg>"""
        return svg
    
    def create_project_icon(self) -> str:
        """Create a project icon SVG"""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{self.stroke_color}" stroke-width="{self.stroke_width}" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
            <line x1="3" y1="9" x2="21" y2="9"></line>
            <line x1="9" y1="21" x2="9" y2="9"></line>
        </svg>"""
        return svg
    
    def svg_to_icon(self, svg_string: str) -> QIcon:
        """Convert SVG string to QIcon using QPainter"""
        pixmap = QPixmap(self.icon_size)
        pixmap.fill(Qt.GlobalColor.transparent)
        
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Simple icon drawing based on type
        self._draw_icon_by_type(painter, svg_string)
        
        painter.end()
        return QIcon(pixmap)
    
    def _draw_icon_by_type(self, painter: QPainter, icon_type: str):
        """Draw icon based on type using QPainter"""
        painter.setPen(QPen(QColor("#000000"), self.stroke_width))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        
        # Simple geometric icons
        if "folder" in icon_type.lower():
            self._draw_folder(painter)
        elif "file" in icon_type.lower():
            self._draw_file(painter)
        elif "home" in icon_type.lower():
            self._draw_home(painter)
        elif "plus" in icon_type.lower() or "add" in icon_type.lower():
            self._draw_plus(painter)
        elif "upload" in icon_type.lower():
            self._draw_upload(painter)
        elif "play" in icon_type.lower():
            self._draw_play(painter)
        elif "settings" in icon_type.lower():
            self._draw_settings(painter)
        elif "help" in icon_type.lower():
            self._draw_help(painter)
        elif "book" in icon_type.lower():
            self._draw_book(painter)
        elif "rocket" in icon_type.lower():
            self._draw_rocket(painter)
        else:
            self._draw_default(painter)
    
    def _draw_folder(self, painter: QPainter):
        """Draw folder icon"""
        rect = painter.window()
        margin = 4
        painter.drawRect(margin, margin + 4, rect.width() - margin * 2, rect.height() - margin - 4)
        painter.drawLine(margin, margin + 4, margin + 6, margin)
        painter.drawLine(margin + 6, margin, rect.width() - margin, margin)
    
    def _draw_file(self, painter: QPainter):
        """Draw file icon"""
        rect = painter.window()
        margin = 4
        painter.drawRect(margin, margin, rect.width() - margin * 2, rect.height() - margin * 2)
        # Folded corner
        painter.drawLine(rect.width() - margin - 6, margin, rect.width() - margin, margin + 6)
        painter.drawLine(rect.width() - margin, margin + 6, rect.width() - margin, rect.height() - margin)
    
    def _draw_home(self, painter: QPainter):
        """Draw home icon"""
        rect = painter.window()
        margin = 4
        # Roof
        path = QPainterPath()
        path.moveTo(margin, rect.height() / 2)
        path.lineTo(rect.width() / 2, margin)
        path.lineTo(rect.width() - margin, rect.height() / 2)
        painter.drawPath(path)
        # House body
        painter.drawRect(margin + 2, rect.height() / 2, rect.width() - margin * 2 - 4, rect.height() / 2 - margin)
    
    def _draw_plus(self, painter: QPainter):
        """Draw plus icon"""
        rect = painter.window()
        center_x = rect.width() / 2
        center_y = rect.height() / 2
        margin = 4
        painter.drawLine(center_x, margin, center_x, rect.height() - margin)
        painter.drawLine(margin, center_y, rect.width() - margin, center_y)
    
    def _draw_upload(self, painter: QPainter):
        """Draw upload icon"""
        rect = painter.window()
        center_x = rect.width() / 2
        margin = 4
        # Arrow pointing up
        path = QPainterPath()
        path.moveTo(center_x, margin)
        path.lineTo(center_x - 4, margin + 6)
        path.moveTo(center_x, margin)
        path.lineTo(center_x + 4, margin + 6)
        painter.drawPath(path)
        # Base line
        painter.drawLine(margin, rect.height() - margin, rect.width() - margin, rect.height() - margin)
    
    def _draw_play(self, painter: QPainter):
        """Draw play icon"""
        rect = painter.window()
        path = QPainterPath()
        path.moveTo(rect.width() / 3, rect.height() / 3)
        path.lineTo(rect.width() / 3, rect.height() * 2 / 3)
        path.lineTo(rect.width() * 2 / 3, rect.height() / 2)
        path.closeSubpath()
        painter.drawPath(path)
    
    def _draw_settings(self, painter: QPainter):
        """Draw settings icon"""
        rect = painter.window()
        center_x = rect.width() / 2
        center_y = rect.height() / 2
        radius = 4
        painter.drawEllipse(int(center_x - radius), int(center_y - radius), radius * 2, radius * 2)
        # Simple gear teeth
        for i in range(4):
            x = center_x + (radius + 2) * (1 if i % 2 == 0 else -1)
            y = center_y if i < 2 else center_y + (radius + 2) * (1 if i == 2 else -1)
            painter.drawEllipse(int(x - 1), int(y - 1), 2, 2)
    
    def _draw_help(self, painter: QPainter):
        """Draw help icon"""
        rect = painter.window()
        center_x = rect.width() / 2
        center_y = rect.height() / 2
        radius = 8
        painter.drawEllipse(int(center_x - radius), int(center_y - radius), radius * 2, radius * 2)
        # Question mark
        painter.drawText(rect.adjusted(4, 4, -4, -4), Qt.AlignmentFlag.AlignCenter, "?")
    
    def _draw_book(self, painter: QPainter):
        """Draw book icon"""
        rect = painter.window()
        margin = 4
        painter.drawRect(margin, margin, rect.width() - margin * 2, rect.height() - margin * 2)
        painter.drawLine(margin, margin + 4, rect.width() - margin, margin + 4)
        # Book pages
        for i in range(3):
            y = margin + 8 + i * 4
            painter.drawLine(margin + 4, y, rect.width() - margin - 4, y)
    
    def _draw_rocket(self, painter: QPainter):
        """Draw rocket icon"""
        rect = painter.window()
        path = QPainterPath()
        path.moveTo(rect.width() / 2, margin := 4)
        path.lineTo(rect.width() - margin, rect.height() - margin)
        path.lineTo(rect.width() / 2, rect.height() - margin - 4)
        path.lineTo(margin, rect.height() - margin)
        path.closeSubpath()
        painter.drawPath(path)
    
    def _draw_default(self, painter: QPainter):
        """Draw default icon (circle)"""
        rect = painter.window()
        center_x = rect.width() / 2
        center_y = rect.height() / 2
        radius = 6
        painter.drawEllipse(int(center_x - radius), int(center_y - radius), radius * 2, radius * 2)
    
    def get_icon(self, icon_name: str) -> QIcon:
        """Get an icon by name"""
        icon_methods = {
            'folder': self.create_folder_icon,
            'file': self.create_file_icon,
            'home': self.create_home_icon,
            'plus': self.create_plus_icon,
            'add': self.create_plus_icon,
            'search': self.create_search_icon,
            'settings': self.create_settings_icon,
            'play': self.create_play_icon,
            'chart': self.create_chart_icon,
            'database': self.create_database_icon,
            'user': self.create_user_icon,
            'message': self.create_message_icon,
            'chat': self.create_message_icon,
            'help': self.create_help_icon,
            'book': self.create_book_icon,
            'rocket': self.create_rocket_icon,
            'upload': self.create_upload_icon,
            'project': self.create_project_icon,
        }
        
        method = icon_methods.get(icon_name.lower())
        if method:
            svg_string = method()
            return self.svg_to_icon(svg_string)
        
        # Fallback to simple text icon
        return self._create_fallback_icon(icon_name)
    
    def _create_fallback_icon(self, text: str) -> QIcon:
        """Create a fallback text icon"""
        pixmap = QPixmap(self.icon_size)
        pixmap.fill(Qt.GlobalColor.transparent)
        
        painter = QPainter(pixmap)
        painter.setPen(QColor("#000000"))
        font = painter.font()
        font.setPixelSize(16)
        font.setBold(True)
        painter.setFont(font)
        
        # Use first letter
        first_char = text[0].upper() if text else "?"
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, first_char)
        painter.end()
        
        return QIcon(pixmap)


# Global SVG icon generator instance
svg_icon_generator = SVGIconGenerator()