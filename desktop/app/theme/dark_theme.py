"""Dark desktop theme for DataMentor AI.

Follows the "Obsidian Tech & Precision Cobalt" design system from the
Taste Skill collection (minimalist-ui, high-end-visual-design, brandkit).
Calibrated for deep focus, long analytical sessions, crisp typography,
and high visual hierarchy.
"""

from __future__ import annotations


class DarkTheme:
    # Surface & Canvas Palette
    BACKGROUND = "#09090b"
    TOP_BAR = "#0f1115"
    PANEL = "#0f1115"
    PANEL_RAISED = "#151820"
    CARD = "#141720"
    CARD_HOVER = "#1a1e2a"
    INPUT = "#0d0f14"
    INPUT_FOCUS = "#121520"
    BORDER = "#1e2230"
    BORDER_STRONG = "#2d3348"

    # Typography Palette
    TEXT = "#ededf0"
    TEXT_MUTED = "#9497a1"
    TEXT_DIM = "#606470"

    # Semantic Accents (Refined & Desaturated)
    ACCENT = "#4e6bf5"       # Authoritative Cobalt / Indigo
    ACCENT_HOVER = "#637cfc"
    ACCENT_DARK = "#3b50c7"
    SUCCESS = "#10b981"      # Emerald (verified grounded, clean stats)
    WARNING = "#f59e0b"      # Amber (skew, high missingness)
    DANGER = "#ef4444"       # Coral Red (data leakage, critical issues)
    INFO = "#38bdf8"         # Sky Blue (archetype tags, citations)

    @classmethod
    def configure(cls, values: dict[str, str]) -> None:
        """Apply runtime palette values while keeping the legacy class API."""
        for name, value in values.items():
            if hasattr(cls, name):
                setattr(cls, name, value)

    @classmethod
    def stylesheet(cls) -> str:
        # Light theme reference: background #f5f6f8, text #1a1a2e
        return f"""
        * {{
            font-family: "Segoe UI Variable Display", "SF Pro Display", -apple-system, system-ui, sans-serif;
            font-size: 13px;
            color: {cls.TEXT};
        }}

        QMainWindow, QWidget#appRoot {{
            background: {cls.BACKGROUND};
        }}

        QLabel {{
            background: transparent;
            color: {cls.TEXT};
        }}

        QLabel#eyebrow {{
            color: {cls.ACCENT};
            font-size: 11px;
            font-weight: 600;
            text-transform: uppercase;
        }}

        QLabel#eyebrowPill {{
            background: rgba(78, 107, 245, 0.12);
            color: {cls.ACCENT};
            border: 1px solid rgba(78, 107, 245, 0.28);
            border-radius: 10px;
            padding: 2px 10px;
            font-size: 10px;
            font-weight: 700;
            letter-spacing: 0.8px;
            text-transform: uppercase;
        }}

        QLabel#statusPill {{
            background: rgba(16, 185, 129, 0.12);
            color: {cls.SUCCESS};
            border: 1px solid rgba(16, 185, 129, 0.3);
            border-radius: 10px;
            padding: 1px 7px;
            font-size: 9px;
            font-weight: 700;
            letter-spacing: 1.0px;
            text-transform: uppercase;
        }}

        QLabel#shortcutTag {{
            color: {cls.TEXT_DIM};
            font-family: monospace;
            font-size: 11px;
            background: {cls.CARD};
            border: 1px solid {cls.BORDER};
            border-radius: 4px;
            padding: 2px 6px;
        }}

        QLabel#sectionLabel {{
            color: {cls.TEXT_MUTED};
            font-size: 10px;
            font-weight: 700;
            letter-spacing: 1.4px;
            text-transform: uppercase;
            padding-bottom: 2px;
        }}

        QLabel#mutedLabel, QLabel#hintLabel {{
            color: {cls.TEXT_MUTED};
            font-size: 12px;
            line-height: 1.45;
        }}

        QLabel#heroTitle {{
            font-size: 36px;
            font-weight: 800;
            letter-spacing: -1.2px;
            color: {cls.TEXT};
        }}

        QLabel#heroSubtitle {{
            font-size: 14px;
            color: {cls.TEXT_MUTED};
            line-height: 1.5;
        }}

        QLabel#panelTitle {{
            font-size: 15px;
            font-weight: 650;
            letter-spacing: -0.3px;
            color: {cls.TEXT};
        }}

        QLabel#projectTitle {{
            font-size: 26px;
            font-weight: 750;
            letter-spacing: -0.6px;
            color: {cls.TEXT};
        }}

        /* Monospace Tabular Figures for Analytics */
        QLabel#metricValue {{
            font-family: "Cascadia Code", "JetBrains Mono", monospace;
            font-size: 28px;
            font-weight: 800;
            color: {cls.TEXT};
        }}

        QLabel#metricLabel {{
            color: {cls.TEXT_MUTED};
            font-size: 9px;
            font-weight: 700;
            letter-spacing: 1.5px;
            text-transform: uppercase;
        }}

        QFrame#topBar {{
            background: {cls.TOP_BAR};
            border-bottom: 1px solid {cls.BORDER};
        }}

        QFrame#sessionTabs {{
            background: {cls.TOP_BAR};
            border-bottom: 1px solid {cls.BORDER};
        }}

        QFrame#leftPanel, QFrame#workspacePanel, QFrame#assistantPanel {{
            background: {cls.PANEL};
            border: none;
        }}

        QFrame#leftPanel {{
            border-right: 1px solid {cls.BORDER};
        }}

        QFrame#assistantPanel {{
            border-left: 1px solid {cls.BORDER};
        }}

        /* Double-Bezel Hardware Cards */
        QFrame#card, QFrame#actionCard, QFrame#metricCard, QFrame#datasetCard {{
            background: {cls.CARD};
            border: 1px solid {cls.BORDER};
            border-radius: 10px;
        }}

        QFrame#card:hover, QFrame#actionCard:hover, QFrame#metricCard:hover {{
            background: {cls.CARD_HOVER};
            border: 1px solid {cls.ACCENT};
        }}

        QFrame#actionIconBox {{
            background: {cls.INPUT};
            border: 1px solid {cls.BORDER};
            border-radius: 8px;
        }}

        QLabel#actionArrow {{
            color: {cls.TEXT_DIM};
            font-size: 14px;
            font-weight: 600;
        }}

        QFrame#actionCard:hover QLabel#actionArrow {{
            color: {cls.ACCENT};
        }}

        /* Glassmorphic Prompt Card */
        QFrame#promptCard {{
            background: {cls.CARD};
            border: 1px solid {cls.BORDER_STRONG};
            border-radius: 14px;
            padding: 2px;
        }}

        QListWidget#sessionActions {{
            background: transparent;
            border: none;
            outline: none;
        }}

        QListWidget#sessionActions::item {{
            background: {cls.CARD};
            border: 1px solid {cls.BORDER};
            border-radius: 6px;
            padding: 4px 10px;
            margin-right: 6px;
            font-size: 11px;
            font-weight: 550;
            color: {cls.TEXT_MUTED};
        }}

        QListWidget#sessionActions::item:hover {{
            background: {cls.CARD_HOVER};
            border-color: {cls.BORDER_STRONG};
            color: {cls.TEXT};
        }}

        QToolBar#navigationToolbar {{
            background: {cls.TOP_BAR};
            border-bottom: 1px solid {cls.BORDER};
            padding: 5px 12px;
            spacing: 6px;
        }}

        QToolBar#navigationToolbar QToolButton {{
            background: transparent;
            border: 1px solid transparent;
            border-radius: 5px;
            padding: 5px 8px;
            color: {cls.TEXT_MUTED};
            font-weight: 500;
        }}

        QToolBar#navigationToolbar QToolButton:hover {{
            background: {cls.CARD_HOVER};
            border-color: {cls.BORDER};
            color: {cls.TEXT};
        }}

        QToolBar#navigationToolbar QToolButton:pressed {{
            background: {cls.ACCENT_DARK};
            color: white;
            padding-top: 6px;
            padding-bottom: 4px;
        }}

        /* Form Inputs & Text Fields */
        QLineEdit, QPlainTextEdit, QTextEdit, QTextBrowser {{
            background: {cls.INPUT};
            color: {cls.TEXT};
            border: 1px solid {cls.BORDER};
            border-radius: 6px;
            selection-background-color: {cls.ACCENT_DARK};
            selection-color: white;
        }}

        /* Custom styling for chat browser well */
        QTextBrowser#chatBrowser {{
            background: {cls.INPUT};
            border: 1px solid {cls.BORDER};
            border-radius: 8px;
        }}

        /* Assistant Prompt Focus */
        QLineEdit#assistantPrompt, QTextEdit#assistantPrompt, QPlainTextEdit#assistantPrompt {{
            background: {cls.INPUT};
            border: 1px solid {cls.BORDER};
            border-radius: 8px;
            padding: 8px;
        }}

        QLineEdit#assistantPrompt:focus, QTextEdit#assistantPrompt:focus, QPlainTextEdit#assistantPrompt:focus {{
            border: 1px solid {cls.ACCENT};
            background: {cls.INPUT_FOCUS};
        }}

        QLineEdit {{
            min-height: 28px;
            padding: 0 10px;
        }}

        QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QTextBrowser:focus {{
            border: 1px solid {cls.ACCENT};
            background: {cls.INPUT_FOCUS};
        }}

        QLineEdit#searchInput {{
            background: {cls.INPUT};
            border: 1px solid {cls.BORDER};
            border-radius: 6px;
            padding-left: 28px;
            color: {cls.TEXT};
        }}

        QLineEdit#searchInput:focus {{
            border-color: {cls.ACCENT};
            background: {cls.INPUT_FOCUS};
        }}

        QLineEdit#welcomePrompt, QPlainTextEdit#welcomePrompt {{
            background: transparent;
            border: none;
            padding: 4px;
            font-size: 13px;
        }}

        QLineEdit#welcomePrompt:focus, QPlainTextEdit#welcomePrompt:focus {{
            border: none;
            background: transparent;
        }}

        /* Buttons */
        QPushButton {{
            background: transparent;
            color: {cls.TEXT};
            border: 1px solid {cls.BORDER};
            border-radius: 6px;
            padding: 6px 14px;
            font-weight: 500;
        }}

        QPushButton:hover {{
            background: {cls.CARD_HOVER};
            border-color: {cls.BORDER_STRONG};
        }}

        QPushButton:pressed {{
            background: {cls.CARD_HOVER};
            border-color: {cls.ACCENT_DARK};
            padding-top: 7px;
            padding-bottom: 5px;
        }}

        QPushButton:disabled {{
            color: {cls.TEXT_DIM};
            background: {cls.PANEL};
            border-color: {cls.BORDER};
        }}

        QPushButton#primaryButton {{
            background: {cls.ACCENT};
            color: #ffffff;
            border: none;
            font-weight: 650;
            border-radius: 6px;
        }}

        QPushButton#primaryButton:hover {{
            background: {cls.ACCENT_HOVER};
        }}

        QPushButton#primaryButton:pressed,
        QToolButton#primaryButton:pressed {{
            background: {cls.ACCENT_DARK};
            padding-top: 7px;
            padding-bottom: 5px;
        }}

        QToolButton#primaryButton {{
            background: {cls.ACCENT};
            color: #ffffff;
            border: none;
            border-radius: 6px;
        }}

        QToolButton#primaryButton:hover {{
            background: {cls.ACCENT_HOVER};
        }}

        QPushButton#ghostButton {{
            background: transparent;
            border: none;
            color: {cls.TEXT_MUTED};
            font-weight: 500;
        }}

        QPushButton#ghostButton:hover {{
            background: {cls.CARD_HOVER};
            color: {cls.TEXT};
        }}

        QToolButton#iconButton {{
            background: transparent;
            border: 1px solid transparent;
            border-radius: 5px;
            padding: 4px;
        }}

        QToolButton#iconButton:hover {{
            background: {cls.CARD_HOVER};
            border-color: {cls.BORDER};
        }}

        QToolButton#profileButton {{
            background: {cls.CARD};
            border: 1px solid {cls.BORDER};
            border-radius: 14px;
        }}

        QToolButton#profileButton:hover {{
            border-color: {cls.ACCENT};
            background: {cls.CARD_HOVER};
        }}

        /* Lists & Navigation Trees */
        QListWidget, QTreeWidget {{
            outline: none;
            border: none;
            background: transparent;
        }}

        QListWidget::item {{
            min-height: 38px;
            padding: 6px 10px;
            border-radius: 6px;
            color: {cls.TEXT_MUTED};
            border-left: 3px solid transparent;
        }}

        QListWidget::item:hover {{
            background: {cls.CARD};
            color: {cls.TEXT};
        }}

        QListWidget::item:selected {{
            background: {cls.CARD_HOVER};
            color: {cls.TEXT};
            border-left: 3px solid {cls.ACCENT};
        }}

        QTreeWidget::item {{
            padding: 6px 4px;
            color: {cls.TEXT_MUTED};
        }}

        QTreeWidget::item:selected {{
            background: {cls.CARD_HOVER};
            color: {cls.TEXT};
        }}

        /* Precision Data Table */
        QTableWidget {{
            background: {cls.CARD};
            border: 1px solid {cls.BORDER};
            border-radius: 6px;
            gridline-color: {cls.BORDER};
            outline: none;
            alternate-background-color: {cls.PANEL};
        }}

        QTableWidget::item {{
            padding: 6px 8px;
            color: {cls.TEXT};
            border-bottom: 1px solid {cls.BORDER};
        }}

        QTableWidget::item:selected {{
            background: {cls.CARD_HOVER};
            color: {cls.TEXT};
        }}

        QHeaderView::section {{
            background: {cls.PANEL_RAISED};
            color: {cls.TEXT_MUTED};
            border: none;
            border-bottom: 1px solid {cls.BORDER};
            padding: 7px 8px;
            font-size: 11px;
            font-weight: 650;
            text-transform: uppercase;
        }}

        /* Menu Bar & Context Menus */
        QMenuBar {{
            background: {cls.TOP_BAR};
            color: {cls.TEXT_MUTED};
            border-bottom: 1px solid {cls.BORDER};
            padding: 2px 6px;
        }}

        QMenuBar::item {{
            background: transparent;
            padding: 5px 9px;
            border-radius: 4px;
        }}

        QMenuBar::item:selected {{
            background: {cls.CARD_HOVER};
            color: {cls.TEXT};
        }}

        QMenu {{
            background: {cls.PANEL_RAISED};
            color: {cls.TEXT};
            border: 1px solid {cls.BORDER_STRONG};
            border-radius: 8px;
            padding: 4px;
        }}

        QMenu::item {{
            padding: 6px 22px 6px 10px;
            border-radius: 4px;
        }}

        QMenu::item:selected {{
            background: {cls.ACCENT};
            color: #ffffff;
        }}

        /* Status Bar */
        QStatusBar#statusBar {{
            background: {cls.TOP_BAR};
            color: {cls.TEXT_DIM};
            border-top: 1px solid {cls.BORDER};
            font-size: 12px;
        }}

        QStatusBar#statusBar::item {{
            border: none;
        }}

        /* Scrolling stays available; the bar itself is never drawn. */
        QScrollBar:vertical, QScrollBar:horizontal {{
            background: transparent;
            width: 0;
            height: 0;
            margin: 0;
            border: none;
        }}

        QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
            background: transparent;
            width: 0;
            height: 0;
            margin: 0;
        }}

        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
            width: 0;
            height: 0;
            background: transparent;
            border: none;
        }}

        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
        QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
            background: transparent;
        }}

        /* Dialog Windows */
        QDialog {{
            background: {cls.PANEL};
            color: {cls.TEXT};
            border-radius: 12px;
        }}

        QGroupBox {{
            background: {cls.CARD};
            border: 1px solid {cls.BORDER};
            border-radius: 8px;
            margin-top: 12px;
            padding: 12px 10px 10px 10px;
        }}

        QGroupBox::title {{
            subcontrol-origin: margin;
            left: 12px;
            padding: 0 5px;
            color: {cls.TEXT};
            font-weight: 650;
        }}

        QTabWidget::pane {{
            background: {cls.PANEL};
            border: 1px solid {cls.BORDER};
            border-radius: 6px;
        }}

        QTabBar::tab {{
            background: {cls.TOP_BAR};
            color: {cls.TEXT_MUTED};
            padding: 6px 14px;
            border: 1px solid transparent;
            border-top-left-radius: 4px;
            border-top-right-radius: 4px;
        }}

        QTabBar::tab:selected {{
            background: {cls.CARD};
            color: {cls.TEXT};
            border-color: {cls.BORDER};
            border-bottom-color: {cls.CARD};
        }}

        QSpinBox, QDoubleSpinBox, QComboBox {{
            background: {cls.INPUT};
            color: {cls.TEXT};
            border: 1px solid {cls.BORDER};
            border-radius: 6px;
            padding: 4px 8px;
            min-height: 26px;
        }}

        QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
            border-color: {cls.ACCENT};
            background: {cls.INPUT_FOCUS};
        }}

        QComboBox::drop-down {{
            subcontrol-origin: padding;
            subcontrol-position: top right;
            width: 20px;
            border-left-width: 0px;
        }}

        QComboBox QAbstractItemView {{
            background: {cls.PANEL_RAISED};
            color: {cls.TEXT};
            border: 1px solid {cls.BORDER_STRONG};
            border-radius: 6px;
            selection-background-color: {cls.ACCENT};
            selection-color: #ffffff;
        }}

        QDialog QLabel {{
            color: {cls.TEXT};
        }}

        /* Progress Bar */
        QProgressBar {{
            background: {cls.INPUT};
            border: 1px solid {cls.BORDER};
            border-radius: 1px;
            height: 3px;
            text-align: center;
            color: transparent;
        }}

        QProgressBar::chunk {{
            background: {cls.ACCENT};
            border-radius: 1px;
        }}

        QScrollArea {{
            background: {cls.BACKGROUND};
            border: none;
        }}

        QScrollArea QWidget#projectPage {{
            background: {cls.BACKGROUND};
        }}

        /* QSplitter */
        QSplitter::handle {{
            background: {cls.BORDER};
        }}

        QSplitter::handle:horizontal {{
            width: 1px;
        }}

        QSplitter::handle:vertical {{
            height: 1px;
        }}

        /* Tooltip */
        QToolTip {{
            background: {cls.PANEL_RAISED};
            color: {cls.TEXT};
            border: 1px solid {cls.BORDER_STRONG};
            border-radius: 6px;
            padding: 6px 10px;
            font-size: 12px;
        }}

        /* ===== Account hub (bottom-left) ===== */
        QFrame#accountHub {{
            background: {cls.PANEL_RAISED};
            border: 1px solid {cls.BORDER};
            border-radius: 9px;
        }}

        QFrame#accountHub:hover {{
            border-color: {cls.BORDER_STRONG};
            background: {cls.CARD_HOVER};
        }}

        QLabel#accountHubName {{
            background: transparent;
            color: {cls.TEXT};
            font-size: 12px;
            font-weight: 600;
        }}

        QLabel#accountHubEmail {{
            background: transparent;
            color: {cls.TEXT_MUTED};
            font-size: 10px;
        }}

        /* ===== In-app settings page ===== */
        QWidget#settingsPage {{
            background: {cls.BACKGROUND};
        }}

        QListWidget#settingsNav {{
            background: transparent;
            border: none;
            outline: none;
        }}

        QListWidget#settingsNav::item {{
            color: {cls.TEXT_MUTED};
            border-radius: 6px;
            padding: 8px 12px;
            margin: 1px 0px;
            border-left: 2px solid transparent;
        }}

        QListWidget#settingsNav::item:hover {{
            background: {cls.CARD};
            color: {cls.TEXT};
        }}

        QListWidget#settingsNav::item:selected {{
            background: {cls.CARD};
            color: {cls.TEXT};
            border-left: 2px solid {cls.ACCENT};
            font-weight: 600;
        }}

        QFrame#settingsCard {{
            background: {cls.CARD};
            border: 1px solid {cls.BORDER};
            border-radius: 10px;
        }}

        QLabel#settingsCardTitle {{
            background: transparent;
            color: {cls.TEXT};
            font-size: 13px;
            font-weight: 700;
        }}

        QPushButton#themeCard {{
            background: {cls.INPUT};
            border: 1px solid {cls.BORDER};
            border-radius: 10px;
            padding: 12px 14px;
            text-align: left;
            color: {cls.TEXT};
            font-size: 13px;
            font-weight: 600;
        }}

        QPushButton#themeCard:hover {{
            border-color: {cls.BORDER_STRONG};
            background: {cls.INPUT_FOCUS};
        }}

        QPushButton#themeCard:checked {{
            border: 2px solid {cls.ACCENT};
            background: {cls.INPUT_FOCUS};
            color: {cls.ACCENT};
        }}

        QPushButton#swatchButton {{
            background: transparent;
            border: 2px solid {cls.BORDER};
            border-radius: 13px;
            min-width: 22px;
            max-width: 22px;
            min-height: 22px;
            max-height: 22px;
        }}

        QPushButton#swatchButton:hover {{
            border-color: {cls.BORDER_STRONG};
        }}

        QPushButton#swatchButton:checked {{
            border: 2px solid {cls.TEXT};
        }}

        QLabel#settingsStatusOk {{
            background: transparent;
            color: {cls.SUCCESS};
            font-size: 12px;
        }}

        QLabel#settingsStatusBad {{
            background: transparent;
            color: {cls.DANGER};
            font-size: 12px;
        }}
        """


# Backwards-compatible function name used by older modules.
get_stylesheet = DarkTheme.stylesheet
