"""Command palette for the desktop shell.

Ctrl+K opens a searchable palette wired to the command registry.
"""

from __future__ import annotations

from typing import Optional
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
    QGraphicsDropShadowEffect,
)
from PyQt6.QtGui import QColor

from app.theme.dark_theme import DarkTheme
from app.theme.icons import make_icon


class CommandPalette(QDialog):
    """Searchable command palette dialog."""

    command_selected = pyqtSignal(str)

    def __init__(self, command_registry, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.command_registry = command_registry
        self.setObjectName("commandPalette")
        self._setup_ui()
        self._setup_connections()

    def _setup_ui(self) -> None:
        """Setup the command palette UI."""
        self.setWindowTitle("Command Palette")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.Popup
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)
        self.resize(640, 420)

        # Outer container for rounded border & soft shadow
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(12, 12, 12, 12)
        outer_layout.setSpacing(0)

        container = QWidget()
        container.setObjectName("paletteContainer")
        container.setStyleSheet(f"""
            QWidget#paletteContainer {{
                background-color: {DarkTheme.TOP_BAR};
                border: 1px solid {DarkTheme.BORDER_STRONG};
                border-radius: 12px;
            }}
        """)

        # Drop shadow for floating effect
        shadow = QGraphicsDropShadowEffect(container)
        shadow.setBlurRadius(28)
        shadow.setColor(QColor(0, 0, 0, 160))
        shadow.setOffset(0, 8)
        container.setGraphicsEffect(shadow)

        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Header Search Bar
        header = QWidget()
        header.setStyleSheet(f"""
            QWidget {{
                background-color: {DarkTheme.INPUT};
                border-top-left-radius: 11px;
                border-top-right-radius: 11px;
                border-bottom: 1px solid {DarkTheme.BORDER};
            }}
        """)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 12, 16, 12)
        header_layout.setSpacing(10)

        search_icon = QLabel()
        search_icon.setPixmap(make_icon("search", DarkTheme.TEXT_MUTED, 14).pixmap(14, 14))
        search_icon.setStyleSheet("background: transparent;")
        header_layout.addWidget(search_icon)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("paletteSearchInput")
        self.search_input.setPlaceholderText("Type a command or search action…")
        self.search_input.setStyleSheet(f"""
            QLineEdit#paletteSearchInput {{
                border: none;
                background: transparent;
                color: {DarkTheme.TEXT};
                font-size: 14px;
                font-weight: 500;
                padding: 0;
            }}
            QLineEdit#paletteSearchInput:focus {{
                border: none;
                outline: none;
            }}
        """)
        header_layout.addWidget(self.search_input, 1)

        esc_pill = QLabel("ESC")
        esc_pill.setStyleSheet(f"""
            background-color: {DarkTheme.CARD};
            color: {DarkTheme.TEXT_DIM};
            font-family: 'Cascadia Code', 'Consolas', monospace;
            font-size: 10px;
            font-weight: 600;
            border: 1px solid {DarkTheme.BORDER};
            border-radius: 4px;
            padding: 2px 6px;
        """)
        header_layout.addWidget(esc_pill)
        layout.addWidget(header)

        # Command list
        self.command_list = QListWidget()
        self.command_list.setObjectName("paletteCommandList")
        self.command_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.command_list.setStyleSheet(f"""
            QListWidget#paletteCommandList {{
                background-color: transparent;
                border: none;
                outline: none;
                padding: 6px;
            }}
            QListWidget#paletteCommandList::item {{
                background-color: transparent;
                border-radius: 8px;
                margin: 2px 4px;
                padding: 0px;
            }}
            QListWidget#paletteCommandList::item:hover {{
                background-color: {DarkTheme.CARD};
            }}
            QListWidget#paletteCommandList::item:selected {{
                background-color: {DarkTheme.CARD_HOVER};
            }}
        """)
        layout.addWidget(self.command_list, 1)

        # Footer status bar
        footer = QWidget()
        footer.setStyleSheet(f"""
            background-color: {DarkTheme.TOP_BAR};
            border-bottom-left-radius: 11px;
            border-bottom-right-radius: 11px;
            border-top: 1px solid {DarkTheme.BORDER};
        """)
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(14, 8, 14, 8)
        
        hint = QLabel("↑↓ Navigate    ↵ Select    ESC Dismiss")
        hint.setStyleSheet(f"font-size: 11px; color: {DarkTheme.TEXT_DIM};")
        footer_layout.addWidget(hint)
        footer_layout.addStretch()

        badge = QLabel("Commands")
        badge.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {DarkTheme.ACCENT}; letter-spacing: 0.8px;")
        footer_layout.addWidget(badge)
        layout.addWidget(footer)

        outer_layout.addWidget(container)

    def _setup_connections(self) -> None:
        """Setup signal connections."""
        self.search_input.textChanged.connect(self._filter_commands)
        self.command_list.itemClicked.connect(self._on_item_selected)
        self.search_input.returnPressed.connect(self._on_return_pressed)

    def _filter_commands(self, text: str) -> None:
        """Filter commands based on search text."""
        self.command_list.clear()

        if not text:
            commands = self.command_registry.get_all()
        else:
            commands = self.command_registry.search(text)

        for command in commands:
            if not command.visible:
                continue

            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, command.id)

            # Create custom item widget
            widget = QWidget()
            widget.setStyleSheet("background: transparent;")
            row_layout = QHBoxLayout(widget)
            row_layout.setContentsMargins(10, 8, 10, 8)
            row_layout.setSpacing(10)

            # Category pill
            category = getattr(command, "category", "") or "General"
            cat_label = QLabel(category.upper())
            cat_label.setStyleSheet(f"""
                font-size: 9px;
                font-weight: 700;
                letter-spacing: 0.6px;
                color: {DarkTheme.TEXT_DIM};
                background: {DarkTheme.INPUT};
                border: 1px solid {DarkTheme.BORDER};
                border-radius: 4px;
                padding: 2px 6px;
            """)
            row_layout.addWidget(cat_label)

            # Command label
            label = QLabel(command.label)
            label.setStyleSheet(f"color: {DarkTheme.TEXT}; font-size: 13px; font-weight: 500;")
            row_layout.addWidget(label, 1)

            # Shortcut pill (if exists)
            if command.shortcut:
                shortcut_label = QLabel(command.shortcut)
                shortcut_label.setStyleSheet(f"""
                    color: {DarkTheme.TEXT_MUTED};
                    font-family: 'Cascadia Code', 'Consolas', monospace;
                    font-size: 11px;
                    background: {DarkTheme.CARD};
                    border: 1px solid {DarkTheme.BORDER};
                    border-radius: 4px;
                    padding: 2px 6px;
                """)
                row_layout.addWidget(shortcut_label)

            item.setSizeHint(widget.sizeHint())
            self.command_list.addItem(item)
            self.command_list.setItemWidget(item, widget)

        if self.command_list.count() > 0:
            self.command_list.setCurrentRow(0)

    def _on_item_selected(self, item: QListWidgetItem) -> None:
        """Handle item selection."""
        cmd_id = item.data(Qt.ItemDataRole.UserRole)
        if cmd_id:
            self.command_selected.emit(cmd_id)
            if hasattr(self.command_registry, "execute"):
                self.command_registry.execute(cmd_id)
        self.close()

    def _on_return_pressed(self) -> None:
        """Handle Enter key in search input."""
        current_item = self.command_list.currentItem()
        if current_item:
            self._on_item_selected(current_item)

    def show_palette(self) -> None:
        """Show the command palette centered on parent."""
        self.search_input.setText("")
        self.search_input.setFocus()
        self._filter_commands("")
        if self.parent():
            parent_geo = self.parent().geometry()
            x = parent_geo.x() + (parent_geo.width() - self.width()) // 2
            y = parent_geo.y() + max(60, (parent_geo.height() - self.height()) // 4)
            self.move(x, y)
        self.show()

    def keyPressEvent(self, event) -> None:
        """Handle keyboard events."""
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        elif event.key() == Qt.Key.Key_Down:
            current_row = self.command_list.currentRow()
            if current_row < self.command_list.count() - 1:
                self.command_list.setCurrentRow(current_row + 1)
        elif event.key() == Qt.Key.Key_Up:
            current_row = self.command_list.currentRow()
            if current_row > 0:
                self.command_list.setCurrentRow(current_row - 1)
        else:
            super().keyPressEvent(event)
