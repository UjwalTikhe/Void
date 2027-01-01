"""Single-line IDE topbar system."""

from __future__ import annotations

from typing import Optional
from PyQt6.QtCore import Qt, QSize, pyqtSignal
from PyQt6.QtGui import QAction, QIcon
from PyQt6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QToolButton,
    QLabel,
    QPushButton,
    QLineEdit,
    QFrame,
)

# Active/inactive tab styling for the Agent and Editor pills.  The active tab
# uses a raised neutral fill (matching the reference chrome) rather than the
# saturated blue, so the account chip and update button stay the only
# coloured elements in the bar.
TAB_QSS = """
    QToolButton {
        background-color: transparent;
        color: #9497a1;
        border: none;
        border-radius: 6px;
        padding: 4px 11px;
        font-size: 12px;
        font-weight: 550;
    }
    QToolButton:hover {
        background-color: rgba(255, 255, 255, 0.06);
        color: #ededf0;
    }
    QToolButton:checked {
        background-color: #1e222b;
        color: #ffffff;
        border: 1px solid #2e3444;
    }
"""


class SingleLineTopBar(QWidget):
    """Single-line IDE topbar with all controls in one row."""
    
    agent_toggled = pyqtSignal(str)  # "agent" or "editor"
    new_session_clicked = pyqtSignal()
    back_clicked = pyqtSignal()
    forward_clicked = pyqtSignal()
    sidebar_toggled = pyqtSignal()
    home_clicked = pyqtSignal()
    
    def __init__(self, command_registry, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.command_registry = command_registry
        self.menu_bar = None  # Set via attach_menu_bar
        self._setup_ui()
        self._setup_style()
        
    def _setup_ui(self) -> None:
        """Setup the single-line topbar UI in target order.

        Order: Agent/Editor tabs, search, split, menu bar, back/forward,
        stretch, layout, update button.
        """
        self.setFixedHeight(36)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 0, 0, 0)
        layout.setSpacing(2)
        
        # Brand mark at the leading edge
        self._add_brand_mark(layout)

        # Agent/Editor toggle
        self._add_agent_editor_toggle(layout)
        
        # Sidebar toggle icon
        self._add_sidebar_toggle(layout)
        
        # Menu bar holder: populated by attach_menu_bar so menus and navigation arrows
        # sit inline in target order: File | Edit | Selection | View | Go | Run | Terminal | Help | <- | ->
        self._menu_holder = QWidget()
        self._menu_holder.setFixedHeight(36)
        self._menu_layout = QHBoxLayout(self._menu_holder)
        self._menu_layout.setContentsMargins(6, 0, 6, 0)
        self._menu_layout.setSpacing(2)
        layout.addWidget(self._menu_holder)
        
        layout.addStretch()
        
        # Window controls (account chip now lives in the bottom-left hub)
        self._add_window_controls(layout)
    
    def attach_menu_bar(self, menu_bar) -> None:
        """Insert the IDE menu bar inline and place navigation arrows directly next to Help."""
        from PyQt6.QtWidgets import QSizePolicy
        self.menu_bar = menu_bar
        menu_bar.setParent(self._menu_holder)
        menu_bar.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        menu_bar.setFixedWidth(menu_bar.sizeHint().width())
        self._menu_holder.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self._menu_layout.addWidget(menu_bar)
        
        # Spacing between Help menu item and navigation arrows (tight 6px gap)
        self._menu_layout.addSpacing(6)
        
        # Place navigation arrows directly next to Help
        self._add_navigation_arrows(self._menu_layout)
    
    def _add_brand_mark(self, layout: QHBoxLayout) -> None:
        """Add the DataMentor brand mark at the far left of the topbar."""
        from app.theme.icons import make_logo_pixmap

        logo = QLabel()
        logo.setPixmap(make_logo_pixmap(22))
        logo.setFixedSize(22, 22)
        logo.setToolTip("DataMentor AI · Home / Welcome")
        logo.setCursor(Qt.CursorShape.PointingHandCursor)
        logo.mousePressEvent = lambda e: self.home_clicked.emit()
        layout.addWidget(logo)
        layout.addSpacing(6)

    def _add_split_icon(self, layout: QHBoxLayout) -> None:
        """Add split-editor icon button next to the search icon."""
        from app.theme.icons import make_icon
        
        split_button = QToolButton()
        split_button.setIcon(make_icon("layout", "#9A9A9A", 16))
        split_button.setFixedSize(28, 28)
        split_button.setToolTip("Split Editor")
        split_button.setStyleSheet("""
            QToolButton {
                background-color: transparent;
                border: none;
                border-radius: 4px;
            }
            QToolButton:hover {
                background-color: rgba(255, 255, 255, 0.06);
            }
        """)
        layout.addWidget(split_button)
        
    def _add_agent_editor_toggle(self, layout: QHBoxLayout) -> None:
        """Add Agent/Editor toggle buttons."""
        # Agent button (active tab)
        self.agent_button = QToolButton()
        self.agent_button.setText("Agent")
        self.agent_button.setCheckable(True)
        self.agent_button.setChecked(True)
        self.agent_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.agent_button.setStyleSheet(TAB_QSS)
        self.agent_button.clicked.connect(lambda: self.agent_toggled.emit("agent"))
        layout.addWidget(self.agent_button)
        
        # Editor button (inactive tab)
        self.editor_button = QToolButton()
        self.editor_button.setText("Editor")
        self.editor_button.setCheckable(True)
        self.editor_button.setChecked(False)
        self.editor_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.editor_button.setStyleSheet(TAB_QSS)
        self.editor_button.clicked.connect(lambda: self.agent_toggled.emit("editor"))
        layout.addWidget(self.editor_button)
        
    def _add_search_icon(self, layout: QHBoxLayout) -> None:
        """Add search icon."""
        from app.theme.icons import make_icon
        
        search_button = QToolButton()
        search_button.setIcon(make_icon("search", "#9A9A9A", 16))
        search_button.setFixedSize(28, 28)
        search_button.setStyleSheet("""
            QToolButton {
                background-color: transparent;
                border: none;
                border-radius: 4px;
            }
            QToolButton:hover {
                background-color: rgba(255, 255, 255, 0.06);
            }
        """)
        layout.addWidget(search_button)
    
    def _add_sidebar_toggle(self, layout: QHBoxLayout) -> None:
        """Add sidebar toggle icon button."""
        from app.theme.icons import make_icon
        
        self.sidebar_button = QToolButton()
        self.sidebar_button.setIcon(make_icon("sidebar", "#EDEDF0", 16))
        self.sidebar_button.setFixedSize(28, 28)
        self.sidebar_button.setToolTip("Toggle Projects Sidebar (Ctrl+B)")
        self.sidebar_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sidebar_button.setStyleSheet("""
            QToolButton {
                background-color: transparent;
                border: 1px solid transparent;
                border-radius: 4px;
            }
            QToolButton:hover {
                background-color: rgba(255, 255, 255, 0.12);
                border: 1px solid rgba(255, 255, 255, 0.18);
            }
            QToolButton:pressed {
                background-color: rgba(255, 255, 255, 0.20);
            }
        """)
        self.sidebar_button.clicked.connect(self.sidebar_toggled.emit)
        layout.addWidget(self.sidebar_button)
        
    def _add_navigation_arrows(self, layout: QHBoxLayout) -> None:
        """Add Back/Forward navigation arrows directly adjacent to Help menu."""
        from app.theme.icons import make_icon
        from app.theme.dark_theme import DarkTheme
        
        nav_style = """
            QToolButton {
                background-color: transparent;
                border: 1px solid transparent;
                border-radius: 4px;
                padding: 2px;
            }
            QToolButton:hover:enabled {
                background-color: rgba(255, 255, 255, 0.12);
                border: 1px solid rgba(255, 255, 255, 0.18);
            }
            QToolButton:pressed:enabled {
                background-color: rgba(255, 255, 255, 0.22);
            }
            QToolButton:disabled {
                background-color: transparent;
                border: 1px solid transparent;
            }
        """

        # Back arrow
        self.back_button = QToolButton()
        self.back_button.setObjectName("navBackButton")
        self.back_button.setIcon(make_icon("arrow-left", DarkTheme.TEXT_DIM, 15))
        self.back_button.setFixedSize(24, 24)
        self.back_button.setToolTip("Back (No previous page)")
        self.back_button.setStyleSheet(nav_style)
        self.back_button.setEnabled(False)
        self.back_button.setCursor(Qt.CursorShape.ArrowCursor)
        self.back_button.clicked.connect(self.back_clicked.emit)
        layout.addWidget(self.back_button)
        
        # Forward arrow
        self.forward_button = QToolButton()
        self.forward_button.setObjectName("navForwardButton")
        self.forward_button.setIcon(make_icon("arrow-right", DarkTheme.TEXT_DIM, 15))
        self.forward_button.setFixedSize(24, 24)
        self.forward_button.setToolTip("Forward (No next page)")
        self.forward_button.setStyleSheet(nav_style)
        self.forward_button.setEnabled(False)
        self.forward_button.setCursor(Qt.CursorShape.ArrowCursor)
        self.forward_button.clicked.connect(self.forward_clicked.emit)
        layout.addWidget(self.forward_button)
        
    def _add_title_input(self, layout: QHBoxLayout) -> None:
        """Deprecated."""
        self.title_input = None
        
    def set_title(self, title: str) -> None:
        """Set the workspace title (no-op)."""
        self.workspace_title = title

    def set_navigation_state(self, can_go_back: bool, can_go_forward: bool) -> None:
        """Update navigation button enabled states, colors, tooltips, and cursors."""
        from app.theme.icons import make_icon
        from app.theme.dark_theme import DarkTheme

        self.back_button.setEnabled(can_go_back)
        self.forward_button.setEnabled(can_go_forward)

        back_color = DarkTheme.TEXT if can_go_back else DarkTheme.TEXT_DIM
        fwd_color = DarkTheme.TEXT if can_go_forward else DarkTheme.TEXT_DIM

        self.back_button.setIcon(make_icon("arrow-left", back_color, 15))
        self.forward_button.setIcon(make_icon("arrow-right", fwd_color, 15))
        self.back_button.setCursor(Qt.CursorShape.PointingHandCursor if can_go_back else Qt.CursorShape.ArrowCursor)
        self.forward_button.setCursor(Qt.CursorShape.PointingHandCursor if can_go_forward else Qt.CursorShape.ArrowCursor)
        self.back_button.setToolTip("Back (Alt+Left)" if can_go_back else "Back (No previous page)")
        self.forward_button.setToolTip("Forward (Alt+Right)" if can_go_forward else "Forward (No next page)")

    def set_menu_bar_visible(self, visible: bool) -> None:
        """Show or hide the inline menu bar slot."""
        self._menu_holder.setVisible(visible)
        
    def _add_window_controls(self, layout: QHBoxLayout) -> None:
        """Add window controls. Sign-in moved to the bottom-left account hub."""
        from app.theme.icons import make_icon
        from app.theme.dark_theme import DarkTheme
        
        # Window control buttons (minimize, maximize, close)
        window_control_style = """
            QToolButton {
                background-color: transparent;
                border: none;
                border-radius: 4px;
                padding: 6px;
            }
            QToolButton:hover {
                background-color: rgba(255, 255, 255, 0.1);
            }
            QToolButton#closeButton:hover {
                background-color: #E81123;
            }
        """
        
        # Minimize button
        self.minimize_button = QToolButton()
        self.minimize_button.setObjectName("minimizeButton")
        self.minimize_button.setFixedSize(38, 36)
        self.minimize_button.setIcon(make_icon("minimize", DarkTheme.TEXT_DIM, 14))
        self.minimize_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.minimize_button.setToolTip("Minimize")
        self.minimize_button.setStyleSheet(window_control_style)
        self.minimize_button.clicked.connect(self._minimize_window)
        layout.addWidget(self.minimize_button)
        
        # Maximize/Restore button
        self.maximize_button = QToolButton()
        self.maximize_button.setObjectName("maximizeButton")
        self.maximize_button.setFixedSize(38, 36)
        self.maximize_button.setIcon(make_icon("maximize", DarkTheme.TEXT_DIM, 14))
        self.maximize_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.maximize_button.setToolTip("Maximize")
        self.maximize_button.setStyleSheet(window_control_style)
        self.maximize_button.clicked.connect(self._maximize_window)
        layout.addWidget(self.maximize_button)
        
        # Close button
        self.close_button = QToolButton()
        self.close_button.setObjectName("closeButton")
        self.close_button.setFixedSize(38, 36)
        self.close_button.setIcon(make_icon("close", DarkTheme.TEXT_DIM, 14))
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.setToolTip("Close")
        self.close_button.setStyleSheet(window_control_style)
        self.close_button.clicked.connect(self._close_window)
        layout.addWidget(self.close_button)

    def _minimize_window(self) -> None:
        """Minimize the main window."""
        if self.window():
            self.window().showMinimized()
    
    def _maximize_window(self) -> None:
        """Maximize or restore the main window."""
        if self.window():
            if self.window().isMaximized():
                self.window().showNormal()
                self.maximize_button.setToolTip("Maximize")
            else:
                self.window().showMaximized()
                self.maximize_button.setToolTip("Restore")
    
    def _close_window(self) -> None:
        """Close the main window."""
        if self.window():
            self.window().close()
        
    def _setup_style(self) -> None:
        """Setup topbar styling."""
        self.apply_theme()

    def apply_theme(self) -> None:
        """Restyle topbar surface, tabs, icons, and window controls for the active theme."""
        from PyQt6.QtGui import QColor
        from app.theme.dark_theme import DarkTheme
        from app.theme.icons import make_icon

        is_light = QColor(DarkTheme.BACKGROUND).lightness() > 128
        bg = DarkTheme.TOP_BAR
        border = DarkTheme.BORDER
        hover_bg = "rgba(15, 23, 42, 0.06)" if is_light else "rgba(255, 255, 255, 0.08)"
        pressed_bg = "rgba(15, 23, 42, 0.12)" if is_light else "rgba(255, 255, 255, 0.18)"
        tab_active_bg = "#eef2f7" if is_light else "#1e222b"
        tab_active_bd = DarkTheme.BORDER_STRONG if is_light else "#2e3444"

        self.setStyleSheet(f"""
            SingleLineTopBar {{
                background-color: {bg};
                border-bottom: 1px solid {border};
            }}
        """)

        tab_qss = f"""
            QToolButton {{
                background-color: transparent;
                color: {DarkTheme.TEXT_MUTED};
                border: 1px solid transparent;
                border-radius: 6px;
                padding: 4px 11px;
                font-size: 12px;
                font-weight: 550;
            }}
            QToolButton:hover {{
                background-color: {hover_bg};
                color: {DarkTheme.TEXT};
            }}
            QToolButton:checked {{
                background-color: {tab_active_bg};
                color: {DarkTheme.TEXT};
                border: 1px solid {tab_active_bd};
            }}
        """
        for btn_name in ("agent_button", "editor_button"):
            btn = getattr(self, btn_name, None)
            if btn is not None:
                btn.setStyleSheet(tab_qss)

        icon_btn_qss = f"""
            QToolButton {{
                background-color: transparent;
                border: 1px solid transparent;
                border-radius: 4px;
                padding: 2px;
            }}
            QToolButton:hover:enabled {{
                background-color: {hover_bg};
                border: 1px solid {border};
            }}
            QToolButton:pressed:enabled {{
                background-color: {pressed_bg};
            }}
            QToolButton:disabled {{
                background-color: transparent;
                border: 1px solid transparent;
            }}
        """
        if hasattr(self, "sidebar_button"):
            self.sidebar_button.setStyleSheet(icon_btn_qss)
            self.sidebar_button.setIcon(make_icon("sidebar", DarkTheme.TEXT_MUTED, 16))
        if hasattr(self, "back_button") and hasattr(self, "forward_button"):
            self.back_button.setStyleSheet(icon_btn_qss)
            self.forward_button.setStyleSheet(icon_btn_qss)
            self.set_navigation_state(self.back_button.isEnabled(), self.forward_button.isEnabled())

        wc_qss = f"""
            QToolButton {{
                background-color: transparent;
                border: none;
                border-radius: 4px;
                padding: 6px;
            }}
            QToolButton:hover {{
                background-color: {hover_bg};
            }}
            QToolButton#closeButton:hover {{
                background-color: #E81123;
            }}
        """
        for btn_name, icon_name in (
            ("minimize_button", "minimize"),
            ("maximize_button", "maximize"),
            ("close_button", "close"),
        ):
            btn = getattr(self, btn_name, None)
            if btn is not None:
                btn.setStyleSheet(wc_qss)
                btn.setIcon(make_icon(icon_name, DarkTheme.TEXT_MUTED, 14))
