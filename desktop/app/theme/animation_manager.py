"""
Animation Manager
Provides advanced animations for PyQt6 desktop application
"""

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QParallelAnimationGroup, QSequentialAnimationGroup, QTimer
from PyQt6.QtWidgets import QWidget, QGraphicsOpacityEffect
from PyQt6.QtGui import QColor
from typing import Optional, Callable


class AnimationManager:
    """Manages advanced animations for UI components"""
    
    @staticmethod
    def fade_in(widget: QWidget, duration: int = 300, callback: Optional[Callable] = None):
        """Fade in animation for widget"""
        if not widget:
            return
        
        opacity_effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(opacity_effect)
        
        animation = QPropertyAnimation(opacity_effect, b"opacity")
        animation.setDuration(duration)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.InOutQuad)
        
        if callback:
            animation.finished.connect(callback)
        
        animation.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        return animation
    
    @staticmethod
    def fade_out(widget: QWidget, duration: int = 300, callback: Optional[Callable] = None):
        """Fade out animation for widget"""
        if not widget:
            return
        
        opacity_effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(opacity_effect)
        
        animation = QPropertyAnimation(opacity_effect, b"opacity")
        animation.setDuration(duration)
        animation.setStartValue(1.0)
        animation.setEndValue(0.0)
        animation.setEasingCurve(QEasingCurve.Type.InOutQuad)
        
        if callback:
            animation.finished.connect(callback)
        
        animation.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        return animation
    
    @staticmethod
    def slide_in(widget: QWidget, direction: str = "left", duration: int = 400, callback: Optional[Callable] = None):
        """Slide in animation for widget"""
        if not widget:
            return
        
        # Get current geometry
        geometry = widget.geometry()
        
        # Calculate start position based on direction
        if direction == "left":
            start_x = -widget.width()
        elif direction == "right":
            start_x = widget.parent().width() if widget.parent() else widget.width()
        elif direction == "top":
            start_y = -widget.height()
        elif direction == "bottom":
            start_y = widget.parent().height() if widget.parent() else widget.height()
        else:
            start_x = -widget.width()
        
        animation = QPropertyAnimation(widget, b"geometry")
        animation.setDuration(duration)
        animation.setStartValue(start_x, geometry.y(), geometry.width(), geometry.height())
        animation.setEndValue(geometry)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        
        if callback:
            animation.finished.connect(callback)
        
        animation.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        return animation
    
    @staticmethod
    def scale_animation(widget: QWidget, scale_factor: float = 1.1, duration: int = 200, callback: Optional[Callable] = None):
        """Scale animation for widget"""
        if not widget:
            return
        
        # Create scale effect using transform
        animation = QPropertyAnimation(widget, b"geometry")
        animation.setDuration(duration)
        
        # Calculate scaled geometry
        current_geometry = widget.geometry()
        center_x = current_geometry.x() + current_geometry.width() / 2
        center_y = current_geometry.y() + current_geometry.height() / 2
        new_width = int(current_geometry.width() * scale_factor)
        new_height = int(current_geometry.height() * scale_factor)
        new_x = int(center_x - new_width / 2)
        new_y = int(center_y - new_height / 2)
        
        animation.setStartValue(current_geometry)
        animation.setEndValue(new_x, new_y, new_width, new_height)
        animation.setEasingCurve(QEasingCurve.Type.OutBack)
        
        if callback:
            animation.finished.connect(callback)
        
        animation.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        return animation
    
    @staticmethod
    def bounce_animation(widget: QWidget, duration: int = 500, callback: Optional[Callable] = None):
        """Bounce animation for widget"""
        if not widget:
            return
        
        animation_group = QSequentialAnimationGroup()
        
        current_geometry = widget.geometry()
        
        # First bounce up
        up_animation = QPropertyAnimation(widget, b"geometry")
        up_animation.setDuration(duration // 4)
        up_animation.setStartValue(current_geometry)
        up_animation.setEndValue(current_geometry.adjusted(0, -10, 0, 0))
        up_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        
        # Bounce down
        down_animation = QPropertyAnimation(widget, b"geometry")
        down_animation.setDuration(duration // 4)
        down_animation.setStartValue(current_geometry.adjusted(0, -10, 0, 0))
        down_animation.setEndValue(current_geometry.adjusted(0, 5, 0, 0))
        down_animation.setEasingCurve(QEasingCurve.Type.InCubic)
        
        # Return to original
        final_animation = QPropertyAnimation(widget, b"geometry")
        final_animation.setDuration(duration // 2)
        final_animation.setStartValue(current_geometry.adjusted(0, 5, 0, 0))
        final_animation.setEndValue(current_geometry)
        final_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        
        animation_group.addAnimation(up_animation)
        animation_group.addAnimation(down_animation)
        animation_group.addAnimation(final_animation)
        
        if callback:
            animation_group.finished.connect(callback)
        
        animation_group.start()
        return animation_group
    
    @staticmethod
    def pulse_animation(widget: QWidget, duration: int = 1000, callback: Optional[Callable] = None):
        """Pulse animation for widget (heartbeat effect)"""
        if not widget:
            return
        
        opacity_effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(opacity_effect)
        
        animation_group = QSequentialAnimationGroup()
        
        # Fade out
        fade_out = QPropertyAnimation(opacity_effect, b"opacity")
        fade_out.setDuration(duration // 4)
        fade_out.setStartValue(1.0)
        fade_out.setEndValue(0.6)
        fade_out.setEasingCurve(QEasingCurve.Type.InOutQuad)
        
        # Fade in
        fade_in = QPropertyAnimation(opacity_effect, b"opacity")
        fade_in.setDuration(duration // 4)
        fade_in.setStartValue(0.6)
        fade_in.setEndValue(1.0)
        fade_in.setEasingCurve(QEasingCurve.Type.InOutQuad)
        
        animation_group.addAnimation(fade_out)
        animation_group.addAnimation(fade_in)
        
        # Loop
        animation_group.setLoopCount(3)
        
        if callback:
            animation_group.finished.connect(callback)
        
        animation_group.start()
        return animation_group
    
    @staticmethod
    def shake_animation(widget: QWidget, duration: int = 400, callback: Optional[Callable] = None):
        """Shake animation for widget (error indication)"""
        if not widget:
            return
        
        animation_group = QSequentialAnimationGroup()
        
        current_geometry = widget.geometry()
        
        # Shake left
        shake_left = QPropertyAnimation(widget, b"geometry")
        shake_left.setDuration(duration // 8)
        shake_left.setStartValue(current_geometry)
        shake_left.setEndValue(current_geometry.adjusted(-5, 0, 0, 0))
        shake_left.setEasingCurve(QEasingCurve.Type.InOutQuad)
        
        # Shake right
        shake_right = QPropertyAnimation(widget, b"geometry")
        shake_right.setDuration(duration // 8)
        shake_right.setStartValue(current_geometry.adjusted(-5, 0, 0, 0))
        shake_right.setEndValue(current_geometry.adjusted(5, 0, 0, 0))
        shake_right.setEasingCurve(QEasingCurve.Type.InOutQuad)
        
        # Return to center
        return_to_center = QPropertyAnimation(widget, b"geometry")
        return_to_center.setDuration(duration // 4)
        return_to_center.setStartValue(current_geometry.adjusted(5, 0, 0, 0))
        return_to_center.setEndValue(current_geometry)
        return_to_center.setEasingCurve(QEasingCurve.Type.OutCubic)
        
        animation_group.addAnimation(shake_left)
        animation_group.addAnimation(shake_right)
        animation_group.addAnimation(return_to_center)
        
        if callback:
            animation_group.finished.connect(callback)
        
        animation_group.start()
        return animation_group
    
    @staticmethod
    def color_transition(widget: QWidget, start_color: QColor, end_color: QColor, duration: int = 500, callback: Optional[Callable] = None):
        """Color transition animation for widget"""
        if not widget:
            return
        
        # This would require a custom property for color
        # For now, we'll just use a simple approach
        widget.setStyleSheet(f"background-color: {end_color.name()};")
        
        if callback:
            QTimer.singleShot(duration, callback)
    
    @staticmethod
    def sequential_animations(*animations, callback: Optional[Callable] = None):
        """Run animations sequentially"""
        animation_group = QSequentialAnimationGroup()
        
        for animation in animations:
            animation_group.addAnimation(animation)
        
        if callback:
            animation_group.finished.connect(callback)
        
        animation_group.start()
        return animation_group
    
    @staticmethod
    def parallel_animations(*animations, callback: Optional[Callable] = None):
        """Run animations in parallel"""
        animation_group = QParallelAnimationGroup()
        
        for animation in animations:
            animation_group.addAnimation(animation)
        
        if callback:
            animation_group.finished.connect(callback)
        
        animation_group.start()
        return animation_group


# Global animation manager instance
animation_manager = AnimationManager()