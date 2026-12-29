"""
Professional Light Theme with Orange Color Scheme
Beautiful, modern light theme with orange accent color (burnt orange - more red, less yellow)
"""

from PyQt6.QtGui import QColor, QPalette, QFont
from PyQt6.QtCore import Qt


class LightTheme:
    """Professional light theme with orange color scheme"""
    
    # Color Palette - Burnt Orange (more red, less yellow)
    PRIMARY = "#E65100"       # Deep burnt orange
    PRIMARY_LIGHT = "#FF6D00"  # Lighter orange
    PRIMARY_DARK = "#AC3E00"   # Darker orange
    SECONDARY = "#FF8F00"      # Amber orange
    
    # Background Colors
    BACKGROUND = "#FFFFFF"           # Pure white
    SURFACE = "#F5F5F5"             # Light gray surface
    SURFACE_VARIANT = "#EEEEEE"      # Slightly darker surface
    CARD = "#FFFFFF"                 # Card background
    
    # Text Colors
    TEXT_PRIMARY = "#212121"         # Almost black
    TEXT_SECONDARY = "#616161"       # Dark gray
    TEXT_DISABLED = "#9E9E9E"        # Disabled gray
    TEXT_HINT = "#757575"            # Hint text
    
    # Border Colors
    BORDER = "#E0E0E0"               # Light border
    BORDER_FOCUS = "#E65100"         # Orange border on focus
    BORDER_HOVER = "#FF6D00"          # Orange border on hover
    
    # Status Colors
    SUCCESS = "#2E7D32"              # Green
    WARNING = "#F57C00"              # Orange warning
    ERROR = "#C62828"                # Red
    INFO = "#0277BD"                 # Blue
    
    # Accent Colors
    ACCENT = "#FF6D00"               # Main accent orange
    ACCENT_LIGHT = "#FFE0B2"         # Light orange
    ACCENT_DARK = "#E65100"          # Dark orange
    
    # Shadow Colors
    SHADOW = "rgba(0, 0, 0, 0.1)"    # Light shadow
    SHADOW_MEDIUM = "rgba(0, 0, 0, 0.15)"  # Medium shadow
    SHADOW_DARK = "rgba(0, 0, 0, 0.2)"     # Dark shadow
    
    # Spacing
    SPACING_XS = 4
    SPACING_SM = 8
    SPACING_MD = 16
    SPACING_LG = 24
    SPACING_XL = 32
    
    # Border Radius
    RADIUS_SM = 4
    RADIUS_MD = 8
    RADIUS_LG = 12
    RADIUS_XL = 16
    
    # Font Sizes
    FONT_SIZE_XS = 11
    FONT_SIZE_SM = 12
    FONT_SIZE_MD = 14
    FONT_SIZE_LG = 16
    FONT_SIZE_XL = 18
    FONT_SIZE_XXL = 24
    
    # Font Weights
    FONT_WEIGHT_NORMAL = 400
    FONT_WEIGHT_MEDIUM = 500
    FONT_WEIGHT_SEMIBOLD = 600
    FONT_WEIGHT_BOLD = 700
    
    @staticmethod
    def get_stylesheet() -> str:
        """Get the complete Qt stylesheet for the light theme"""
        return f"""
        /* Global Styles */
        * {{
            font-family: 'Segoe UI', 'Roboto', 'Helvetica Neue', Arial, sans-serif;
            color: {LightTheme.TEXT_PRIMARY};
        }}
        
        QMainWindow {{
            background-color: {LightTheme.BACKGROUND};
            color: {LightTheme.TEXT_PRIMARY};
        }}
        
        QWidget {{
            background-color: {LightTheme.BACKGROUND};
            color: {LightTheme.TEXT_PRIMARY};
        }}
        
        /* Panel Animations */
        #leftPanel, #centerPanel, #rightPanel {{
            background-color: {LightTheme.SURFACE};
            border: 1px solid {LightTheme.BORDER};
            border-radius: {LightTheme.RADIUS_MD}px;
            transition: all 0.3s ease-in-out;
        }}
        
        #leftPanel:hover, #centerPanel:hover, #rightPanel:hover {{
            border-color: {LightTheme.PRIMARY};
            box-shadow: 0 2px 8px {LightTheme.SHADOW};
        }}
        
        /* Header Styles */
        #panelHeader {{
            color: {LightTheme.TEXT_PRIMARY};
            font-size: {LightTheme.FONT_SIZE_LG}px;
            font-weight: {LightTheme.FONT_WEIGHT_BOLD};
            padding: {LightTheme.SPACING_MD}px;
            background-color: {LightTheme.CARD};
            border-radius: {LightTheme.RADIUS_SM}px;
            border-bottom: 2px solid {LightTheme.PRIMARY};
        }}
        
        /* Welcome Screen */
        #welcomeWidget {{
            background-color: {LightTheme.BACKGROUND};
        }}
        
        #welcomeLabel {{
            color: {LightTheme.TEXT_PRIMARY};
            font-size: {LightTheme.FONT_SIZE_XXL}px;
            font-weight: {LightTheme.FONT_WEIGHT_BOLD};
        }}
        
        #subtitleLabel {{
            color: {LightTheme.TEXT_SECONDARY};
            font-size: {LightTheme.FONT_SIZE_MD}px;
        }}
        
        /* Action Cards with Hover Animations */
        #actionCard {{
            background-color: {LightTheme.CARD};
            border: 1px solid {LightTheme.BORDER};
            border-radius: {LightTheme.RADIUS_LG}px;
            padding: {LightTheme.SPACING_LG}px;
            transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        }}
        
        #actionCard:hover {{
            background-color: {LightTheme.SURFACE};
            border-color: {LightTheme.PRIMARY};
            box-shadow: 0 8px 16px {LightTheme.SHADOW_MEDIUM};
            transform: translateY(-4px) scale(1.02);
        }}
        
        #actionCard:pressed {{
            transform: translateY(-2px) scale(1.01);
            box-shadow: 0 4px 8px {LightTheme.SHADOW};
        }}
        
        #cardIconButton {{
            background-color: {LightTheme.ACCENT_LIGHT};
            border: none;
            border-radius: {LightTheme.RADIUS_MD}px;
            color: {LightTheme.PRIMARY};
        }}
        
        #cardIconButton:hover {{
            background-color: {LightTheme.PRIMARY};
            color: white;
        }}
        
        #cardIcon {{
            font-size: 32px;
            color: {LightTheme.PRIMARY};
        }}
        
        #cardTitle {{
            color: {LightTheme.TEXT_PRIMARY};
            font-size: {LightTheme.FONT_SIZE_MD}px;
            font-weight: {LightTheme.FONT_WEIGHT_SEMIBOLD};
        }}
        
        #cardDescription {{
            color: {LightTheme.TEXT_SECONDARY};
            font-size: {LightTheme.FONT_SIZE_SM}px;
        }}
        
        /* Chat Area with Focus Animations */
        #chatArea {{
            background-color: {LightTheme.BACKGROUND};
            color: {LightTheme.TEXT_PRIMARY};
            border: 1px solid {LightTheme.BORDER};
            border-radius: {LightTheme.RADIUS_MD}px;
            padding: {LightTheme.SPACING_MD}px;
            transition: all 0.2s ease-in-out;
        }}
        
        #chatArea:focus {{
            border: 2px solid {LightTheme.PRIMARY};
            box-shadow: 0 0 0 3px {LightTheme.ACCENT_LIGHT};
        }}
        
        #chatInput {{
            background-color: {LightTheme.BACKGROUND};
            color: {LightTheme.TEXT_PRIMARY};
            border: 1px solid {LightTheme.BORDER};
            border-radius: {LightTheme.RADIUS_MD}px;
            padding: {LightTheme.SPACING_SM}px;
            transition: all 0.2s ease-in-out;
        }}
        
        #chatInput:focus {{
            border: 2px solid {LightTheme.PRIMARY};
            background-color: {LightTheme.BACKGROUND};
            box-shadow: 0 0 0 3px {LightTheme.ACCENT_LIGHT};
        }}
        
        #sendButton {{
            background-color: {LightTheme.PRIMARY};
            color: white;
            border: none;
            border-radius: {LightTheme.RADIUS_MD}px;
            padding: {LightTheme.SPACING_SM}px {LightTheme.SPACING_MD}px;
            font-weight: {LightTheme.FONT_WEIGHT_SEMIBOLD};
        }}
        
        #sendButton:hover {{
            background-color: {LightTheme.PRIMARY_LIGHT};
        }}
        
        #sendButton:pressed {{
            background-color: {LightTheme.PRIMARY_DARK};
        }}
        
        /* Status Bar */
        #statusBar {{
            background-color: {LightTheme.SURFACE_VARIANT};
            color: {LightTheme.TEXT_SECONDARY};
            border-top: 1px solid {LightTheme.BORDER};
        }}
        
        /* Icon Buttons with Hover Animations */
        #iconButton {{
            background-color: transparent;
            border: none;
            border-radius: {LightTheme.RADIUS_SM}px;
            padding: 0;
            transition: all 0.2s ease-in-out;
        }}
        
        #iconButton:hover {{
            background-color: {LightTheme.ACCENT_LIGHT};
            transform: scale(1.1);
        }}
        
        #iconButton:pressed {{
            background-color: {LightTheme.PRIMARY};
            transform: scale(0.95);
        }}
        
        /* Card Icon Buttons with Animations */
        #cardIconButton {{
            background-color: {LightTheme.ACCENT_LIGHT};
            border: none;
            border-radius: {LightTheme.RADIUS_MD}px;
            color: {LightTheme.PRIMARY};
            transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        }}
        
        #cardIconButton:hover {{
            background-color: {LightTheme.PRIMARY};
            color: white;
            transform: scale(1.15) rotate(5deg);
            box-shadow: 0 4px 8px {LightTheme.SHADOW};
        }}
        
        #cardIconButton:pressed {{
            transform: scale(1.05) rotate(0deg);
        }}
        
        /* Menu Bar */
        QMenuBar {{
            background-color: {LightTheme.SURFACE};
            color: {LightTheme.TEXT_PRIMARY};
            border: none;
            padding: {LightTheme.SPACING_XS}px {LightTheme.SPACING_SM}px;
        }}
        
        QMenuBar::item {{
            background-color: transparent;
            padding: {LightTheme.SPACING_SM}px {LightTheme.SPACING_MD}px;
            border-radius: {LightTheme.RADIUS_SM}px;
        }}
        
        QMenuBar::item:selected {{
            background-color: {LightTheme.ACCENT_LIGHT};
            color: {LightTheme.PRIMARY};
        }}
        
        /* Tool Bar with Hover Animations */
        QToolBar {{
            background-color: {LightTheme.SURFACE};
            color: {LightTheme.TEXT_PRIMARY};
            border: none;
            spacing: {LightTheme.SPACING_SM}px;
            padding: {LightTheme.SPACING_SM}px {LightTheme.SPACING_MD}px;
        }}
        
        QToolBar QToolButton {{
            background-color: transparent;
            border: none;
            padding: {LightTheme.SPACING_SM}px;
            border-radius: {LightTheme.RADIUS_SM}px;
            transition: all 0.2s ease-in-out;
        }}
        
        QToolBar QToolButton:hover {{
            background-color: {LightTheme.ACCENT_LIGHT};
            transform: scale(1.05);
        }}
        
        QToolBar QToolButton:pressed {{
            background-color: {LightTheme.PRIMARY};
            transform: scale(0.95);
        }}
        
        /* Profile Button (Gmail-style) */
        #profileButton {{
            background-color: transparent;
            border: 2px solid {LightTheme.BORDER};
            border-radius: 20px;
            transition: all 0.2s ease-in-out;
        }}
        
        #profileButton:hover {{
            border-color: {LightTheme.PRIMARY};
            background-color: {LightTheme.ACCENT_LIGHT};
        }}
        
        #profileButton:pressed {{
            background-color: {LightTheme.PRIMARY};
        }}
        
        /* Profile Menu */
        #profileMenu {{
            background-color: {LightTheme.BACKGROUND};
            border: 1px solid {LightTheme.BORDER};
            border-radius: {LightTheme.RADIUS_MD}px;
            padding: {LightTheme.SPACING_SM}px;
        }}
        
        #profileMenu::item {{
            padding: {LightTheme.SPACING_SM}px {LightTheme.SPACING_MD}px;
            border-radius: {LightTheme.RADIUS_SM}px;
        }}
        
        #profileMenu::item:selected {{
            background-color: {LightTheme.ACCENT_LIGHT};
            color: {LightTheme.PRIMARY};
        }}
        
        #profileMenu::item:disabled {{
            color: {LightTheme.TEXT_SECONDARY};
            font-weight: bold;
        }}
        
        /* Project Tree with Hover Animations */
        #projectTree {{
            background-color: {LightTheme.BACKGROUND};
            color: {LightTheme.TEXT_PRIMARY};
            border: none;
            outline: none;
            border-radius: {LightTheme.RADIUS_SM}px;
            transition: all 0.2s ease-in-out;
        }}
        
        #projectTree::item {{
            padding: {LightTheme.SPACING_SM}px;
            border-radius: {LightTheme.RADIUS_SM}px;
            transition: all 0.2s ease-in-out;
        }}
        
        #projectTree::item:selected {{
            background-color: {LightTheme.ACCENT_LIGHT};
            color: {LightTheme.PRIMARY};
            transform: translateX(4px);
        }}
        
        #projectTree::item:hover {{
            background-color: {LightTheme.SURFACE};
            transform: translateX(2px);
        }}
        
        /* Dialog Styles */
        QDialog {{
            background-color: {LightTheme.BACKGROUND};
            color: {LightTheme.TEXT_PRIMARY};
        }}
        
        #dialogHeader {{
            color: {LightTheme.TEXT_PRIMARY};
            font-size: {LightTheme.FONT_SIZE_XXL}px;
            font-weight: {LightTheme.FONT_WEIGHT_BOLD};
        }}
        
        #dialogSubtitle {{
            color: {LightTheme.TEXT_SECONDARY};
            font-size: {LightTheme.FONT_SIZE_MD}px;
        }}
        
        #fieldLabel {{
            color: {LightTheme.TEXT_PRIMARY};
            font-size: {LightTheme.FONT_SIZE_SM}px;
            font-weight: {LightTheme.FONT_WEIGHT_SEMIBOLD};
        }}
        
        /* Input Fields with Focus Animations */
        QLineEdit {{
            background-color: {LightTheme.BACKGROUND};
            color: {LightTheme.TEXT_PRIMARY};
            border: 1px solid {LightTheme.BORDER};
            border-radius: {LightTheme.RADIUS_MD}px;
            padding: {LightTheme.SPACING_SM}px {LightTheme.SPACING_MD}px;
            font-size: {LightTheme.FONT_SIZE_MD}px;
            transition: all 0.2s ease-in-out;
        }}
        
        QLineEdit:focus {{
            border: 2px solid {LightTheme.PRIMARY};
            background-color: {LightTheme.BACKGROUND};
            box-shadow: 0 0 0 3px {LightTheme.ACCENT_LIGHT};
        }}
        
        QLineEdit:hover {{
            border-color: {LightTheme.BORDER_FOCUS};
        }}
        
        QLineEdit:disabled {{
            background-color: {LightTheme.SURFACE};
            color: {LightTheme.TEXT_DISABLED};
        }}
        
        /* Primary Buttons with Animations */
        #primaryButton {{
            background-color: {LightTheme.PRIMARY};
            color: white;
            border: none;
            border-radius: {LightTheme.RADIUS_MD}px;
            padding: {LightTheme.SPACING_MD}px {LightTheme.SPACING_LG}px;
            font-size: {LightTheme.FONT_SIZE_MD}px;
            font-weight: {LightTheme.FONT_WEIGHT_SEMIBOLD};
            transition: all 0.2s ease-in-out;
        }}
        
        #primaryButton:hover {{
            background-color: {LightTheme.PRIMARY_LIGHT};
            transform: translateY(-1px);
            box-shadow: 0 4px 8px {LightTheme.SHADOW_MEDIUM};
        }}
        
        #primaryButton:pressed {{
            background-color: {LightTheme.PRIMARY_DARK};
            transform: translateY(0px);
            box-shadow: 0 2px 4px {LightTheme.SHADOW};
        }}
        
        #primaryButton:focus {{
            outline: 2px solid {LightTheme.PRIMARY};
            outline-offset: 2px;
        }}
        
        #secondaryButton {{
            background-color: {LightTheme.SURFACE};
            color: {LightTheme.TEXT_PRIMARY};
            border: 1px solid {LightTheme.BORDER};
            border-radius: {LightTheme.RADIUS_MD}px;
            padding: {LightTheme.SPACING_MD}px {LightTheme.SPACING_LG}px;
            font-size: {LightTheme.FONT_SIZE_MD}px;
            font-weight: {LightTheme.FONT_WEIGHT_MEDIUM};
            transition: all 0.2s ease-in-out;
        }}
        
        #secondaryButton:hover {{
            background-color: {LightTheme.SURFACE_VARIANT};
            border-color: {LightTheme.PRIMARY};
            transform: translateY(-1px);
            box-shadow: 0 2px 6px {LightTheme.SHADOW};
        }}
        
        #secondaryButton:pressed {{
            background-color: {LightTheme.PRIMARY};
            color: white;
            transform: translateY(0px);
        }}
        
        /* Link Buttons with Hover Animations */
        #linkButton {{
            background-color: transparent;
            color: {LightTheme.PRIMARY};
            border: none;
            font-size: {LightTheme.FONT_SIZE_SM}px;
            text-decoration: underline;
            padding: 0;
            transition: all 0.2s ease-in-out;
        }}
        
        #linkButton:hover {{
            color: {LightTheme.PRIMARY_LIGHT};
            transform: translateX(2px);
        }}
        
        /* Checkboxes with Hover Animation */
        #rememberCheckbox {{
            color: {LightTheme.TEXT_SECONDARY};
            font-size: {LightTheme.FONT_SIZE_SM}px;
            transition: all 0.2s ease-in-out;
        }}
        
        #rememberCheckbox:hover {{
            color: {LightTheme.TEXT_PRIMARY};
        }}
        
        #rememberCheckbox::indicator {{
            transition: all 0.2s ease-in-out;
        }}
        
        #rememberCheckbox::indicator:hover {{
            border-color: {LightTheme.PRIMARY};
        }}
        
        /* Progress Bar with Animation */
        #strengthBar {{
            background-color: {LightTheme.SURFACE};
            border-radius: 2px;
            height: 4px;
            transition: all 0.3s ease-in-out;
        }}
        
        #strengthBar::chunk {{
            background-color: {LightTheme.PRIMARY};
            border-radius: 2px;
            transition: width 0.3s ease-in-out, background-color 0.3s ease-in-out;
        }}
        
        #strengthLabel {{
            color: {LightTheme.TEXT_SECONDARY};
            font-size: {LightTheme.FONT_SIZE_XS}px;
            transition: color 0.2s ease-in-out;
        }}
        
        /* Labels with Animation */
        #registerLabel, #loginLabel {{
            color: {LightTheme.TEXT_SECONDARY};
            font-size: {LightTheme.FONT_SIZE_SM}px;
        }}
        
        #loadingText {{
            color: {LightTheme.TEXT_SECONDARY};
            font-size: {LightTheme.FONT_SIZE_SM}px;
            animation: pulse-text 1.5s ease-in-out infinite;
        }}
        
        @keyframes pulse-text {{
            0%, 100% {{
                opacity: 0.6;
            }}
            50% {{
                opacity: 1.0;
            }}
        }}
        
        /* Scrolling stays available; the bar itself is never drawn. */
        QScrollBar:vertical, QScrollBar:horizontal {{
            background-color: transparent;
            width: 0;
            height: 0;
            margin: 0;
            border: none;
        }}

        QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
            background-color: transparent;
            width: 0;
            height: 0;
            margin: 0;
        }}

        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
            width: 0;
            height: 0;
            background-color: transparent;
            border: none;
        }}

        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
        QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
            background-color: transparent;
        }}
        
        /* Splitter with Hover Animation */
        QSplitter::handle {{
            background-color: {LightTheme.BORDER};
            transition: background-color 0.2s ease-in-out;
        }}
        
        QSplitter::handle:hover {{
            background-color: {LightTheme.PRIMARY};
            transform: scaleY(1.2);
        }}
        
        /* Animations */
        #actionCard {{
            transition: background-color 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
        }}
        
        QPushButton {{
            transition: background-color 0.15s ease;
        }}
        
        QLineEdit {{
            transition: border-color 0.15s ease;
        }}
        """
    
    @staticmethod
    def get_color_palette() -> dict:
        """Get the color palette as a dictionary"""
        return {
            'primary': LightTheme.PRIMARY,
            'primary_light': LightTheme.PRIMARY_LIGHT,
            'primary_dark': LightTheme.PRIMARY_DARK,
            'secondary': LightTheme.SECONDARY,
            'background': LightTheme.BACKGROUND,
            'surface': LightTheme.SURFACE,
            'surface_variant': LightTheme.SURFACE_VARIANT,
            'card': LightTheme.CARD,
            'text_primary': LightTheme.TEXT_PRIMARY,
            'text_secondary': LightTheme.TEXT_SECONDARY,
            'text_disabled': LightTheme.TEXT_DISABLED,
            'text_hint': LightTheme.TEXT_HINT,
            'border': LightTheme.BORDER,
            'border_focus': LightTheme.BORDER_FOCUS,
            'border_hover': LightTheme.BORDER_HOVER,
            'success': LightTheme.SUCCESS,
            'warning': LightTheme.WARNING,
            'error': LightTheme.ERROR,
            'info': LightTheme.INFO,
            'accent': LightTheme.ACCENT,
            'accent_light': LightTheme.ACCENT_LIGHT,
            'accent_dark': LightTheme.ACCENT_DARK,
        }