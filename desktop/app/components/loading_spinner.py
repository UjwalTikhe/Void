"""
Loading Spinner Component
Professional loading spinner with animations for DataMentor AI desktop application
"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, QPointF
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QFont
from typing import Optional


class LoadingSpinner(QWidget):
    """Professional loading spinner widget with animations"""
    
    def __init__(self, size: int = 40, color: str = "#E65100", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.size = size
        self.color = QColor(color)
        self.angle = 0
        self.is_loading = False
        self.animation_timer = QTimer()
        self.animation_timer.timeout.connect(self._update_angle)
        
        self.setFixedSize(size, size)
    
    def start_loading(self):
        """Start the loading animation"""
        self.is_loading = True
        self.animation_timer.start(50)  # 20 FPS
        self.update()
    
    def stop_loading(self):
        """Stop the loading animation"""
        self.is_loading = False
        self.animation_timer.stop()
        self.angle = 0
        self.update()
    
    def _update_angle(self):
        """Update the rotation angle"""
        self.angle = (self.angle + 15) % 360
        self.update()
    
    def paintEvent(self, event):
        """Paint the loading spinner"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        if not self.is_loading:
            return
        
        # Draw the spinner
        painter.setPen(Qt.PenStyle.NoPen)
        
        # Draw arcs with varying opacity
        center = self.size / 2
        radius = self.size / 2 - 4
        
        for i in range(12):
            start_angle = self.angle + i * 30
            end_angle = start_angle + 20
            
            # Calculate opacity based on position
            arc_angle = (i * 30) % 360
            normalized_angle = arc_angle / 360
            opacity = 1.0 - normalized_angle * 0.8
            
            color = QColor(self.color)
            color.setAlphaF(opacity)
            painter.setBrush(QBrush(color))
            
            painter.drawPie(
                int(center - radius),
                int(center - radius),
                int(radius * 2),
                int(radius * 2),
                int(start_angle * 16),
                int(end_angle * 16)
            )
    
    def sizeHint(self):
        """Return the size hint for the widget"""
        return self.size, self.size


class LoadingWidget(QWidget):
    """Complete loading widget with spinner and text"""
    
    def __init__(self, text: str = "Loading...", size: int = 40, color: str = "#E65100", parent: Optional[QWidget] = None):
        super().__init__(parent)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Create spinner
        self.spinner = LoadingSpinner(size, color)
        layout.addWidget(self.spinner, 0, Qt.AlignmentFlag.AlignCenter)
        
        # Create text label
        self.text_label = QLabel(text)
        self.text_label.setObjectName("loadingText")
        self.text_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.text_label)
        
        self.spinner.start_loading()
    
    def set_text(self, text: str):
        """Set the loading text"""
        self.text_label.setText(text)
    
    def stop(self):
        """Stop the loading animation"""
        self.spinner.stop_loading()
        self.hide()
    
    def start(self):
        """Start the loading animation"""
        self.spinner.start_loading()
        self.show()


class CircularProgress(QWidget):
    """Circular progress indicator with percentage"""
    
    def __init__(self, size: int = 100, color: str = "#E65100", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.size = size
        self.color = QColor(color)
        self.progress = 0  # 0-100
        self.setFixedSize(size, size)
    
    def set_progress(self, value: int):
        """Set the progress percentage (0-100)"""
        self.progress = max(0, min(100, value))
        self.update()
    
    def paintEvent(self, event):
        """Paint the circular progress"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        center = self.size / 2
        radius = self.size / 2 - 4
        
        # Draw background circle
        painter.setPen(QPen(QColor("#E0E0E0"), 4))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(int(center - radius), int(center - radius), int(radius * 2), int(radius * 2))
        
        # Draw progress arc
        if self.progress > 0:
            painter.setPen(QPen(self.color, 4))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            
            start_angle = 90
            span_angle = int(360 * (self.progress / 100))
            
            painter.drawArc(
                int(center - radius),
                int(center - radius),
                int(radius * 2),
                int(radius * 2),
                int(start_angle * 16),
                int(span_angle * 16)
            )
        
        # Draw percentage text
        painter.setPen(QColor("#212121"))
        painter.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        painter.drawText(
            self.rect(),
            Qt.AlignmentFlag.AlignCenter,
            f"{self.progress}%"
        )