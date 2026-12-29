"""
File Explorer Component
VS Code-style file explorer with hover dropdown menus
"""

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QTimer, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)


from app.theme.dark_theme import DarkTheme


class HoverDropdownMenu(QFrame):
    """Dropdown menu with fade-in/fade-out animations"""
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setObjectName("hoverDropdown")
        self.setStyleSheet(f"""
            QFrame#hoverDropdown {{
                background-color: {DarkTheme.PANEL_RAISED};
                border: 1px solid {DarkTheme.BORDER_STRONG};
                border-radius: 8px;
                padding: 4px;
            }}
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(2)
        
        self.items = []
        self.setup_ui()
        
        # Animation properties
        self.opacity = 0.0
        self.fade_animation = None
    
    def setup_ui(self):
        """Setup dropdown menu UI"""
        # Create menu items
        self.open_action = self._create_menu_item("Open")
        self.open_with_action = self._create_menu_item("Open With...")
        self.copy_path_action = self._create_menu_item("Copy Path")
        self.rename_action = self._create_menu_item("Rename")
        self.delete_action = self._create_menu_item("Delete")
        
        self.items = [
            self.open_action,
            self.open_with_action,
            self.copy_path_action,
            self.rename_action,
            self.delete_action
        ]
    
    def _create_menu_item(self, text: str) -> QPushButton:
        """Create a menu item button"""
        button = QPushButton(text)
        button.setObjectName("dropdownItem")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setStyleSheet(f"""
            QPushButton#dropdownItem {{
                background: transparent;
                border: none;
                border-radius: 4px;
                padding: 6px 12px;
                text-align: left;
                color: {DarkTheme.TEXT};
                font-size: 12px;
            }}
            QPushButton#dropdownItem:hover {{
                background: {DarkTheme.CARD_HOVER};
                color: #ffffff;
            }}
        """)
        return button
    
    def show_at_position(self, x: int, y: int):
        """Show dropdown at specified position with fade-in animation"""
        self.move(x, y)
        self.show()
        self._fade_in()
    
    def _fade_in(self):
        """Fade in animation"""
        self.opacity = 0.0
        self.setWindowOpacity(self.opacity)
        
        self.fade_animation = QPropertyAnimation(self, b"windowOpacity")
        self.fade_animation.setDuration(200)
        self.fade_animation.setStartValue(0.0)
        self.fade_animation.setEndValue(1.0)
        self.fade_animation.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self.fade_animation.start()
    
    def _fade_out(self):
        """Fade out animation"""
        self.fade_animation = QPropertyAnimation(self, b"windowOpacity")
        self.fade_animation.setDuration(150)
        self.fade_animation.setStartValue(1.0)
        self.fade_animation.setEndValue(0.0)
        self.fade_animation.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self.fade_animation.finished.connect(self.hide)
        self.fade_animation.start()
    
    def mouseLeaveEvent(self, event):
        """Handle mouse leave event - fade out"""
        QTimer.singleShot(100, self._fade_out)
        super().mouseLeaveEvent(event)


class FileExplorerItem(QTreeWidgetItem):
    """File explorer item with hover dropdown support"""
    
    def __init__(self, parent, file_path: Path, is_folder: bool = False):
        super().__init__(parent)
        self.file_path = file_path
        self.is_folder = is_folder
        self.dropdown_menu = None
        self.hover_timer = None
        
        self.setText(0, file_path.name)
        self.setup_icon()
    
    def setup_icon(self):
        """Setup icon based on file type"""
        from app.theme.svg_icons import svg_icon_generator
        
        if self.is_folder:
            self.setIcon(0, svg_icon_generator.get_icon('folder'))
        elif self.file_path.suffix in ['.py', '.pyw']:
            self.setIcon(0, svg_icon_generator.get_icon('file'))
        elif self.file_path.suffix in ['.md', '.txt']:
            self.setIcon(0, svg_icon_generator.get_icon('book'))
        else:
            self.setIcon(0, svg_icon_generator.get_icon('file'))
    
    def show_dropdown(self, x: int, y: int):
        """Show hover dropdown menu"""
        if self.dropdown_menu is None:
            self.dropdown_menu = HoverDropdownMenu()
        
        self.dropdown_menu.show_at_position(x, y)
    
    def hide_dropdown(self):
        """Hide dropdown menu"""
        if self.dropdown_menu:
            self.dropdown_menu._fade_out()


class FileExplorer(QWidget):
    """VS Code-style file explorer with hover dropdowns"""
    
    file_selected = pyqtSignal(Path)
    
    def __init__(self, project_root: Path, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.project_root = project_root
        self.current_dropdown = None
        self.hover_timer = None
        self.setup_ui()
        
        # Load files with error handling
        QTimer.singleShot(100, self.load_files)  # Delay loading to avoid blocking UI
    
    def setup_ui(self):
        """Setup file explorer UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Header
        header = QLabel("EXPLORER")
        header.setObjectName("explorerHeader")
        header.setStyleSheet(f"""
            QLabel#explorerHeader {{
                padding: 10px 14px;
                font-size: 10px;
                font-weight: 700;
                letter-spacing: 1px;
                color: {DarkTheme.TEXT_MUTED};
                background-color: {DarkTheme.TOP_BAR};
                border-bottom: 1px solid {DarkTheme.BORDER};
            }}
        """)
        layout.addWidget(header)
        
        # File tree
        self.file_tree = QTreeWidget()
        self.file_tree.setHeaderHidden(True)
        self.file_tree.setObjectName("fileTree")
        self.file_tree.setStyleSheet(f"""
            QTreeWidget#fileTree {{
                background-color: {DarkTheme.BACKGROUND};
                border: none;
                outline: none;
                padding: 6px 4px;
            }}
            QTreeWidget#fileTree::item {{
                padding: 6px 8px;
                margin: 1px 4px;
                border-radius: 6px;
                color: {DarkTheme.TEXT};
                font-size: 12px;
                border-left: 2px solid transparent;
            }}
            QTreeWidget#fileTree::item:hover {{
                background-color: {DarkTheme.CARD};
            }}
            QTreeWidget#fileTree::item:selected {{
                background-color: {DarkTheme.CARD_HOVER};
                border-left: 2px solid {DarkTheme.ACCENT};
                color: #ffffff;
            }}
        """)
        
        # Enable hover tracking
        self.file_tree.setMouseTracking(True)
        
        # Connect signals
        self.file_tree.itemEntered.connect(self._on_item_entered)
        self.file_tree.itemClicked.connect(self._on_item_clicked)
        
        layout.addWidget(self.file_tree)
    
    def _on_item_entered(self, item: QTreeWidgetItem, column: int):
        """Handle item hover - disabled for now to avoid issues"""
        pass  # Hover dropdowns disabled temporarily
    
    def _show_dropdown_delayed(self, item: FileExplorerItem):
        """Show dropdown for item with error handling"""
        pass  # Disabled temporarily
    
    def _on_item_clicked(self, item: QTreeWidgetItem, column: int):
        """Handle item click"""
        pass  # Disabled temporarily
    
    def load_files(self):
        """Load files from project root with error handling"""
        try:
            self.file_tree.clear()
            
            # Add project root
            self._item_count = 0
            root_item = FileExplorerItem(self.file_tree, self.project_root, is_folder=True)
            root_item.setExpanded(True)
            
            # Load files recursively with depth limit to prevent hanging
            self._load_directory(self.project_root, root_item, max_depth=3)
            
        except Exception as e:
            print(f"Error loading files: {e}")
            # Show error message in tree
            error_item = QTreeWidgetItem(self.file_tree, [f"Error loading files: {str(e)}"])
            error_item.setForeground(0, Qt.GlobalColor.red)
    
    def _load_directory(self, directory: Path, parent_item: FileExplorerItem, max_depth: int = 3, current_depth: int = 0):
        """Load directory contents with depth limit"""
        if current_depth >= max_depth:
            return
            
        try:
            for item in sorted(directory.iterdir()):
                if getattr(self, "_item_count", 0) >= 1500:
                    break
                self._item_count = getattr(self, "_item_count", 0) + 1
                if (
                    item.name.startswith('.')
                    or item.name in {
                        '__pycache__',
                        'node_modules',
                        'desktop_venv',
                        'venv',
                        'uploads',
                        'dist',
                        'build',
                    }
                ):
                    continue
                
                if item.is_dir():
                    folder_item = FileExplorerItem(parent_item, item, is_folder=True)
                    self._load_directory(item, folder_item, max_depth, current_depth + 1)
                elif item.is_file():
                    FileExplorerItem(parent_item, item, is_folder=False)
        except PermissionError:
            pass
        except Exception as e:
            print(f"Error loading directory {directory}: {e}")
