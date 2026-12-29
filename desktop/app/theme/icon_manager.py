"""
Professional Icon Manager
Provides professional black-colored symbols for the desktop application
Uses Qt's standard style icons and custom SVG icons where needed
"""

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont
from PyQt6.QtCore import Qt, QSize
from pathlib import Path


class IconManager:
    """Manages professional icons for the desktop application"""
    
    # Icon categories
    CATEGORY_NAVIGATION = "navigation"
    CATEGORY_ACTION = "action"
    CATEGORY_FILE = "file"
    CATEGORY_STATUS = "status"
    CATEGORY_SOCIAL = "social"
    
    def __init__(self):
        self.app = QApplication.instance()
        self.style = self.app.style() if self.app else None
        
        # Icon cache
        self._icon_cache = {}
    
    def get_icon(self, icon_name: str, size: QSize = None) -> QIcon:
        """Get an icon by name with optional size"""
        cache_key = f"{icon_name}_{size.width() if size else 'default'}_{size.height() if size else 'default'}"
        
        if cache_key in self._icon_cache:
            return self._icon_cache[cache_key]
        
        icon = self._create_icon(icon_name, size)
        self._icon_cache[cache_key] = icon
        return icon
    
    def _create_icon(self, icon_name: str, size: QSize = None) -> QIcon:
        """Create an icon based on standard Qt icons or custom SVG"""
        # Map icon names to Qt standard icons
        icon_mapping = {
            # Navigation icons
            'home': 'SP_DirHomeIcon',
            'back': 'SP_ArrowBack',
            'forward': 'SP_ArrowForward',
            'up': 'SP_ArrowUp',
            'down': 'SP_ArrowDown',
            'refresh': 'SP_BrowserReload',
            
            # File icons
            'file': 'SP_FileIcon',
            'folder': 'SP_DirIcon',
            'new_file': 'SP_FileIcon',
            'open_file': 'SP_DialogOpenButton',
            'save': 'SP_DialogSaveButton',
            'download': 'SP_DialogSaveButton',
            
            # Action icons
            'add': 'SP_DialogApplyButton',
            'remove': 'SP_DialogCancelButton',
            'edit': 'SP_FileDialogDetailedView',
            'delete': 'SP_TrashIcon',
            'search': 'SP_FileDialogContentsView',
            'settings': 'SP_FileDialogDetailedView',
            'help': 'SP_DialogHelpButton',
            
            # Media icons
            'play': 'SP_MediaPlay',
            'pause': 'SP_MediaPause',
            'stop': 'SP_MediaStop',
            
            # Communication icons
            'chat': 'SP_DialogHelpButton',
            'message': 'SP_DialogHelpButton',
            'mail': 'SP_DialogHelpButton',
            
            # Status icons
            'success': 'SP_DialogApplyButton',
            'warning': 'SP_MessageBoxWarning',
            'error': 'SP_MessageBoxCritical',
            'info': 'SP_MessageBoxInformation',
            'question': 'SP_MessageBoxQuestion',
            
            # Window icons
            'close': 'SP_DialogCloseButton',
            'minimize': 'SP_TitleBarMinButton',
            'maximize': 'SP_TitleBarMaxButton',
            'restore': 'SP_TitleBarNormalButton',
            
            # Misc icons
            'copy': 'SP_FileDialogContentsView',
            'paste': 'SP_FileDialogContentsView',
            'cut': 'SP_FileDialogContentsView',
            'undo': 'SP_DialogCancelButton',
            'redo': 'SP_DialogApplyButton',
        }
        
        # Try to get standard Qt icon
        if icon_name in icon_mapping and self.style:
            standard_icon = self.style.standardIcon(getattr(self.style, icon_mapping[icon_name]))
            if not standard_icon.isNull():
                return self._colorize_icon(standard_icon, QColor("#000000"), size)
        
        # Create custom text-based icon as fallback
        return self._create_text_icon(icon_name, size)
    
    def _colorize_icon(self, icon: QIcon, color: QColor, size: QSize = None) -> QIcon:
        """Colorize an icon with the specified color"""
        if size is None:
            size = QSize(24, 24)
        
        pixmap = icon.pixmap(size)
        if pixmap.isNull():
            return icon
        
        # Create a new pixmap with the desired color
        colored_pixmap = QPixmap(size)
        colored_pixmap.fill(Qt.GlobalColor.transparent)
        
        painter = QPainter(colored_pixmap)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.drawPixmap(0, 0, pixmap)
        painter.end()
        
        return QIcon(colored_pixmap)
    
    def _create_text_icon(self, text: str, size: QSize = None) -> QIcon:
        """Create a text-based icon as fallback"""
        if size is None:
            size = QSize(24, 24)
        
        pixmap = QPixmap(size)
        pixmap.fill(Qt.GlobalColor.transparent)
        
        painter = QPainter(pixmap)
        painter.setPen(QColor("#000000"))
        font = QFont("Arial", max(8, size.width() // 3))
        font.setBold(True)
        painter.setFont(font)
        
        # Get first letter of text as icon
        first_char = text[0].upper() if text else "?"
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, first_char)
        painter.end()
        
        return QIcon(pixmap)
    
    def get_action_icon(self, action: str) -> QIcon:
        """Get an icon for a specific action"""
        action_icons = {
            'new_project': 'folder',
            'open_project': 'folder',
            'import_dataset': 'file',
            'run_analysis': 'play',
            'save': 'save',
            'settings': 'settings',
            'help': 'help',
            'logout': 'close',
        }
        
        icon_name = action_icons.get(action, 'file')
        return self.get_icon(icon_name)
    
    def get_status_icon(self, status: str) -> QIcon:
        """Get an icon for a status"""
        status_icons = {
            'success': 'success',
            'warning': 'warning',
            'error': 'error',
            'info': 'info',
            'loading': 'refresh',
        }
        
        icon_name = status_icons.get(status, 'info')
        return self.get_icon(icon_name)
    
    def get_navigation_icon(self, nav: str) -> QIcon:
        """Get an icon for navigation"""
        nav_icons = {
            'home': 'home',
            'back': 'back',
            'forward': 'forward',
            'up': 'up',
            'down': 'down',
        }
        
        icon_name = nav_icons.get(nav, 'home')
        return self.get_icon(icon_name)


# Global icon manager instance
icon_manager = IconManager()