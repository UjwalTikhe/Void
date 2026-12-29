"""IDE Menu Bar with all menus and submenus.

Implements File, Edit, Selection, View, Go, Run, Terminal, Help menus
with full keyboard navigation and animations.
"""

from __future__ import annotations

from typing import Optional, Dict, List
from PyQt6.QtCore import Qt, QSize, pyqtSignal
from PyQt6.QtGui import QAction, QIcon, QKeySequence
from PyQt6.QtWidgets import (
    QMenuBar,
    QMenu,
    QWidget,
)


class IDEMenuBar(QMenuBar):
    """Professional IDE menu bar with all menus."""
    
    def __init__(self, command_registry, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.command_registry = command_registry
        self._setup_style()
        self._create_menus()
        
    def _setup_style(self) -> None:
        """Setup menu bar styling."""
        self.apply_theme()

    def apply_theme(self) -> None:
        """Restyle menu bar and dropdown menus for the active theme."""
        from app.theme.dark_theme import DarkTheme

        self.setStyleSheet(f"""
            QMenuBar {{
                background-color: transparent;
                color: {DarkTheme.TEXT_MUTED};
                border: none;
                padding: 0px;
                font-size: 12px;
            }}
            QMenuBar::item {{
                background-color: transparent;
                padding: 4px 8px;
                border-radius: 4px;
                margin: 1px;
            }}
            QMenuBar::item:selected {{
                background-color: {DarkTheme.CARD_HOVER};
                color: {DarkTheme.TEXT};
            }}
            QMenuBar::item:pressed {{
                background-color: {DarkTheme.ACCENT};
                color: #ffffff;
            }}
            QMenu {{
                background-color: {DarkTheme.PANEL_RAISED};
                color: {DarkTheme.TEXT};
                border: 1px solid {DarkTheme.BORDER_STRONG};
                border-radius: 8px;
                padding: 4px;
                min-width: 240px;
            }}
            QMenu::item {{
                padding: 6px 22px;
                border-radius: 4px;
                margin: 1px;
            }}
            QMenu::item:selected {{
                background-color: {DarkTheme.ACCENT};
                color: #ffffff;
            }}
            QMenu::item:disabled {{
                color: {DarkTheme.TEXT_DIM};
            }}
            QMenu::separator {{
                height: 1px;
                background-color: {DarkTheme.BORDER};
                margin: 4px 8px;
            }}
        """)
        
    def _create_menus(self) -> None:
        """Create all IDE menus."""
        self._create_file_menu()
        self._create_edit_menu()
        self._create_selection_menu()
        self._create_view_menu()
        self._create_go_menu()
        self._create_run_menu()
        self._create_terminal_menu()
        self._create_help_menu()
        
    def _create_file_menu(self) -> None:
        """Create File menu."""
        file_menu = self.addMenu("File")
        
        # New Text File
        self._add_menu_item(file_menu, "New Text File", "Ctrl+N", "file.new")
        
        # New File...
        self._add_menu_item(file_menu, "New File...", "Ctrl+Alt+Shift+N", "file.newAdvanced")
        
        # New Window
        self._add_menu_item(file_menu, "New Window", "Ctrl+Shift+N", "file.newWindow")
        
        # New Window with Profile (submenu)
        profile_menu = file_menu.addMenu("New Window with Profile")
        self._add_menu_item(profile_menu, "Default", "", "file.newWindowDefault")
        self._add_menu_item(profile_menu, "New Agent Window", "", "file.newAgentWindow")
        
        file_menu.addSeparator()
        
        # Open File...
        self._add_menu_item(file_menu, "Open File...", "Ctrl+O", "file.open")
        
        # Open Folder...
        self._add_menu_item(file_menu, "Open Folder...", "Ctrl+K Ctrl+O", "file.openFolder")
        
        # Open Workspace from File
        self._add_menu_item(file_menu, "Open Workspace from File...", "", "file.openWorkspace")
        
        # Open Recent (submenu)
        recent_menu = file_menu.addMenu("Open Recent")
        self._add_menu_item(recent_menu, "Clear Recent", "", "file.clearRecent")
        
        file_menu.addSeparator()
        
        # Add Folder to Workspace
        self._add_menu_item(file_menu, "Add Folder to Workspace...", "", "file.addFolder")
        
        # Save Workspace As
        self._add_menu_item(file_menu, "Save Workspace As...", "", "file.saveWorkspace")
        
        # Duplicate Workspace
        self._add_menu_item(file_menu, "Duplicate Workspace", "", "file.duplicateWorkspace")
        
        file_menu.addSeparator()
        
        # Save
        self._add_menu_item(file_menu, "Save", "Ctrl+S", "file.save")
        
        # Save As
        self._add_menu_item(file_menu, "Save As...", "Ctrl+Shift+S", "file.saveAs")
        
        # Save All
        self._add_menu_item(file_menu, "Save All", "Ctrl+K S", "file.saveAll")
        
        file_menu.addSeparator()
        
        # Share (submenu)
        share_menu = file_menu.addMenu("Share")
        self._add_menu_item(share_menu, "Copy Link", "", "file.shareLink")
        self._add_menu_item(share_menu, "Publish to Gallery", "", "file.publish")
        
        # Auto Save
        self._add_checkable_menu_item(file_menu, "Auto Save", "", "file.autoSave")
        
        # Preferences (submenu)
        prefs_menu = file_menu.addMenu("Preferences")
        self._add_menu_item(prefs_menu, "Settings", "Ctrl+,", "file.settings")
        self._add_menu_item(prefs_menu, "Keyboard Shortcuts", "Ctrl+K Ctrl+S", "file.shortcuts")
        self._add_menu_item(prefs_menu, "Themes", "", "file.themes")
        
        file_menu.addSeparator()
        
        # Revert File
        self._add_menu_item(file_menu, "Revert File", "", "file.revert")
        
        # Close Editor
        self._add_menu_item(file_menu, "Close Editor", "Ctrl+F4", "file.closeEditor")
        
        # Close Workspace
        self._add_menu_item(file_menu, "Close Workspace", "Ctrl+K F", "file.closeWorkspace")
        
        # Close Window
        self._add_menu_item(file_menu, "Close Window", "Alt+F4", "file.closeWindow")
        
        file_menu.addSeparator()
        
        # Exit
        self._add_menu_item(file_menu, "Exit", "", "file.exit")
        
    def _create_edit_menu(self) -> None:
        """Create Edit menu."""
        edit_menu = self.addMenu("Edit")
        
        # Undo/Redo
        self._add_menu_item(edit_menu, "Undo", "Ctrl+Z", "edit.undo")
        self._add_menu_item(edit_menu, "Redo", "Ctrl+Y", "edit.redo")
        
        edit_menu.addSeparator()
        
        # Cut/Copy/Paste
        self._add_menu_item(edit_menu, "Cut", "Ctrl+X", "edit.cut")
        self._add_menu_item(edit_menu, "Copy", "Ctrl+C", "edit.copy")
        self._add_menu_item(edit_menu, "Paste", "Ctrl+V", "edit.paste")
        
        edit_menu.addSeparator()
        
        # Find/Replace
        self._add_menu_item(edit_menu, "Find", "Ctrl+F", "edit.find")
        self._add_menu_item(edit_menu, "Replace", "Ctrl+H", "edit.replace")
        
        edit_menu.addSeparator()
        
        # Find in Files
        self._add_menu_item(edit_menu, "Find in Files", "Ctrl+Shift+F", "edit.findInFiles")
        self._add_menu_item(edit_menu, "Replace in Files", "Ctrl+Shift+H", "edit.replaceInFiles")
        
        edit_menu.addSeparator()
        
        # Comments
        self._add_menu_item(edit_menu, "Toggle Line Comment", "Ctrl+/", "edit.toggleLineComment")
        self._add_menu_item(edit_menu, "Toggle Block Comment", "Shift+Alt+A", "edit.toggleBlockComment")
        
        # Emmet
        self._add_menu_item(edit_menu, "Emmet: Expand Abbreviation", "Tab", "edit.emmetExpand")
        
    def _create_selection_menu(self) -> None:
        """Create Selection menu."""
        selection_menu = self.addMenu("Selection")
        
        # Select All
        self._add_menu_item(selection_menu, "Select All", "Ctrl+A", "selection.selectAll")
        
        # Expand/Shrink Selection
        self._add_menu_item(selection_menu, "Expand Selection", "Shift+Alt+Right", "selection.expand")
        self._add_menu_item(selection_menu, "Shrink Selection", "Shift+Alt+Left", "selection.shrink")
        
        selection_menu.addSeparator()
        
        # Line operations
        self._add_menu_item(selection_menu, "Copy Line Up", "Shift+Alt+Up", "selection.copyLineUp")
        self._add_menu_item(selection_menu, "Copy Line Down", "Shift+Alt+Down", "selection.copyLineDown")
        self._add_menu_item(selection_menu, "Move Line Up", "Alt+Up", "selection.moveLineUp")
        self._add_menu_item(selection_menu, "Move Line Down", "Alt+Down", "selection.moveLineDown")
        self._add_menu_item(selection_menu, "Duplicate Selection", "Ctrl+D", "selection.duplicate")
        
        selection_menu.addSeparator()
        
        # Multi-cursor
        self._add_menu_item(selection_menu, "Add Cursor Above", "Ctrl+Alt+Up", "selection.addCursorAbove")
        self._add_menu_item(selection_menu, "Add Cursor Below", "Ctrl+Alt+Down", "selection.addCursorBelow")
        self._add_menu_item(selection_menu, "Add Cursors to Line Ends", "Shift+Alt+I", "selection.addCursorsToLineEnds")
        
        selection_menu.addSeparator()
        
        # Occurrences
        self._add_menu_item(selection_menu, "Add Next Occurrence", "Ctrl+D", "selection.addNextOccurrence")
        self._add_menu_item(selection_menu, "Add Previous Occurrence", "Ctrl+Shift+D", "selection.addPreviousOccurrence")
        self._add_menu_item(selection_menu, "Select All Occurrences", "Ctrl+Shift+L", "selection.selectAllOccurrences")
        
        selection_menu.addSeparator()
        
        # Multi-cursor mode
        self._add_checkable_menu_item(selection_menu, "Switch to Ctrl+Click for Multi-Cursor", "", "selection.ctrlClickMultiCursor")
        self._add_menu_item(selection_menu, "Column Selection Mode", "Shift+Alt+C", "selection.columnMode")
        
    def _create_view_menu(self) -> None:
        """Create View menu."""
        view_menu = self.addMenu("View")
        
        # Command Palette
        self._add_menu_item(view_menu, "Command Palette...", "Ctrl+K", "view.commandPalette")
        self._add_menu_item(view_menu, "Open View...", "", "view.openView")
        
        view_menu.addSeparator()
        
        # Appearance (submenu)
        appearance_menu = view_menu.addMenu("Appearance")
        self._add_checkable_menu_item(appearance_menu, "Toggle Sidebar", "Ctrl+B", "view.toggleSidebar")
        self._add_checkable_menu_item(appearance_menu, "Toggle Panel", "Ctrl+J", "view.togglePanel")
        self._add_checkable_menu_item(appearance_menu, "Toggle Status Bar", "", "view.toggleStatusBar")
        self._add_checkable_menu_item(appearance_menu, "Toggle Activity Bar", "", "view.toggleActivityBar")
        self._add_checkable_menu_item(appearance_menu, "Full Screen", "F11", "view.fullScreen")
        self._add_checkable_menu_item(appearance_menu, "Zen Mode", "Ctrl+K Z", "view.zenMode")
        appearance_menu.addSeparator()
        self._add_menu_item(appearance_menu, "Zoom In", "Ctrl++", "view.zoomIn")
        self._add_menu_item(appearance_menu, "Zoom Out", "Ctrl+-", "view.zoomOut")
        self._add_menu_item(appearance_menu, "Reset Zoom", "Ctrl+0", "view.resetZoom")
        
        # Editor Layout (submenu)
        layout_menu = view_menu.addMenu("Editor Layout")
        self._add_menu_item(layout_menu, "Single", "", "view.layoutSingle")
        self._add_menu_item(layout_menu, "Two Columns", "", "view.layoutTwoColumns")
        self._add_menu_item(layout_menu, "Three Columns", "", "view.layoutThreeColumns")
        layout_menu.addSeparator()
        self._add_menu_item(layout_menu, "Split Up", "Ctrl+K \\", "view.splitUp")
        self._add_menu_item(layout_menu, "Split Down", "Ctrl+K -", "view.splitDown")
        self._add_menu_item(layout_menu, "Split Left", "Ctrl+K [", "view.splitLeft")
        self._add_menu_item(layout_menu, "Split Right", "Ctrl+K ]", "view.splitRight")
        
        view_menu.addSeparator()
        
        # Panels
        self._add_checkable_menu_item(view_menu, "Codemaps", "", "view.codemaps")
        self._add_menu_item(view_menu, "Explorer", "Ctrl+Shift+E", "view.explorer")
        self._add_menu_item(view_menu, "Search", "Ctrl+Shift+F", "view.search")
        self._add_menu_item(view_menu, "Source Control", "Ctrl+Shift+G", "view.sourceControl")
        self._add_menu_item(view_menu, "DeepWiki", "", "view.deepWiki")
        self._add_menu_item(view_menu, "Run", "Ctrl+Shift+D", "view.run")
        self._add_menu_item(view_menu, "Extensions", "Ctrl+Shift+X", "view.extensions")
        
        view_menu.addSeparator()
        
        # Browser
        self._add_menu_item(view_menu, "Browser", "Ctrl+Alt+/", "view.browser")
        
        view_menu.addSeparator()
        
        # Output panels
        self._add_menu_item(view_menu, "Problems", "Ctrl+Shift+M", "view.problems")
        self._add_menu_item(view_menu, "Output", "Ctrl+Shift+U", "view.output")
        self._add_menu_item(view_menu, "Debug Console", "Ctrl+Shift+Y", "view.debugConsole")
        self._add_menu_item(view_menu, "Terminal", "Ctrl+`", "view.terminal")
        
        view_menu.addSeparator()
        
        # Word Wrap
        self._add_checkable_menu_item(view_menu, "Word Wrap", "Alt+Z", "view.wordWrap")
        
    def _create_go_menu(self) -> None:
        """Create Go menu."""
        go_menu = self.addMenu("Go")
        
        # Navigation
        self._add_menu_item(go_menu, "Back", "Alt+Left", "go.back")
        self._add_menu_item(go_menu, "Forward", "Alt+Right", "go.forward")
        self._add_menu_item(go_menu, "Last Edit Location", "Ctrl+K Ctrl+Q", "go.lastEditLocation")
        
        go_menu.addSeparator()
        
        # Switch (submenus)
        switch_editor_menu = go_menu.addMenu("Switch Editor")
        self._add_menu_item(switch_editor_menu, "Next Editor", "Ctrl+Tab", "go.nextEditor")
        self._add_menu_item(switch_editor_menu, "Previous Editor", "Ctrl+Shift+Tab", "go.previousEditor")
        
        switch_group_menu = go_menu.addMenu("Switch Group")
        self._add_menu_item(switch_group_menu, "Next Group", "Ctrl+PgUp", "go.nextGroup")
        self._add_menu_item(switch_group_menu, "Previous Group", "Ctrl+PgDown", "go.previousGroup")
        
        go_menu.addSeparator()
        
        # Navigation
        self._add_menu_item(go_menu, "Go to File...", "Ctrl+P", "go.toFile")
        self._add_menu_item(go_menu, "Go to Symbol in Workspace...", "Ctrl+T", "go.toSymbolWorkspace")
        
        go_menu.addSeparator()
        
        # Symbol navigation
        self._add_menu_item(go_menu, "Go to Symbol in Editor...", "Ctrl+Shift+O", "go.toSymbolEditor")
        self._add_menu_item(go_menu, "Go to Definition", "F12", "go.toDefinition")
        self._add_menu_item(go_menu, "Go to Declaration", "Ctrl+F12", "go.toDeclaration")
        self._add_menu_item(go_menu, "Go to Type Definition", "", "go.toTypeDefinition")
        self._add_menu_item(go_menu, "Go to Implementations", "Ctrl+F12", "go.toImplementations")
        self._add_menu_item(go_menu, "Go to References", "Shift+F12", "go.toReferences")
        
        go_menu.addSeparator()
        
        # Line navigation
        self._add_menu_item(go_menu, "Go to Line/Column...", "Ctrl+Shift+G", "go.toLine")
        self._add_menu_item(go_menu, "Go to Bracket", "Ctrl+Shift+\\", "go.toBracket")
        
        go_menu.addSeparator()
        
        # Problem navigation
        self._add_menu_item(go_menu, "Next Problem", "F8", "go.nextProblem")
        self._add_menu_item(go_menu, "Previous Problem", "Shift+F8", "go.previousProblem")
        
        go_menu.addSeparator()
        
        # Change navigation
        self._add_menu_item(go_menu, "Next Change", "Alt+F3", "go.nextChange")
        self._add_menu_item(go_menu, "Previous Change", "Shift+Alt+F3", "go.previousChange")
        
    def _create_run_menu(self) -> None:
        """Create Run menu."""
        run_menu = self.addMenu("Run")
        
        # Debug controls
        self._add_menu_item(run_menu, "Start Debugging", "F5", "run.startDebugging")
        self._add_menu_item(run_menu, "Run Without Debugging", "Ctrl+F5", "run.runNoDebug")
        
        run_menu.addSeparator()
        
        self._add_menu_item(run_menu, "Stop Debugging", "Shift+F5", "run.stopDebugging")
        self._add_menu_item(run_menu, "Restart Debugging", "Ctrl+Shift+F5", "run.restartDebugging")
        
        run_menu.addSeparator()
        
        # Configuration
        self._add_menu_item(run_menu, "Open Configurations", "", "run.openConfigurations")
        self._add_menu_item(run_menu, "Add Configuration...", "", "run.addConfiguration")
        
        run_menu.addSeparator()
        
        # Step controls
        self._add_menu_item(run_menu, "Step Over", "F10", "run.stepOver")
        self._add_menu_item(run_menu, "Step Into", "F11", "run.stepInto")
        self._add_menu_item(run_menu, "Step Out", "Shift+F11", "run.stepOut")
        self._add_menu_item(run_menu, "Continue", "F5", "run.continue")
        
        run_menu.addSeparator()
        
        # Breakpoints
        self._add_menu_item(run_menu, "Toggle Breakpoint", "F9", "run.toggleBreakpoint")
        
        breakpoint_menu = run_menu.addMenu("New Breakpoint")
        self._add_menu_item(breakpoint_menu, "Conditional Breakpoint...", "", "run.conditionalBreakpoint")
        self._add_menu_item(breakpoint_menu, "Logpoint...", "", "run.logpoint")
        
        run_menu.addSeparator()
        
        # Breakpoint management
        self._add_menu_item(run_menu, "Enable All Breakpoints", "", "run.enableAllBreakpoints")
        self._add_menu_item(run_menu, "Disable All Breakpoints", "", "run.disableAllBreakpoints")
        self._add_menu_item(run_menu, "Remove All Breakpoints", "", "run.removeAllBreakpoints")
        
        run_menu.addSeparator()
        
        # Additional debuggers
        self._add_menu_item(run_menu, "Install Additional Debuggers...", "", "run.installDebuggers")
        
    def _create_terminal_menu(self) -> None:
        """Create Terminal menu."""
        terminal_menu = self.addMenu("Terminal")
        
        # Terminal controls
        self._add_menu_item(terminal_menu, "New Terminal", "Ctrl+Shift+`", "terminal.new")
        self._add_menu_item(terminal_menu, "Split Terminal", "Ctrl+Shift+5", "terminal.split")
        self._add_menu_item(terminal_menu, "New Terminal Window", "Ctrl+Shift+Alt+`", "terminal.newWindow")
        
        terminal_menu.addSeparator()
        
        # Tasks
        self._add_menu_item(terminal_menu, "Run Task...", "", "terminal.runTask")
        self._add_menu_item(terminal_menu, "Run Build Task...", "Ctrl+Shift+B", "terminal.runBuildTask")
        self._add_menu_item(terminal_menu, "Run Active File", "", "terminal.runActiveFile")
        self._add_menu_item(terminal_menu, "Run Selected Text", "", "terminal.runSelectedText")
        
        terminal_menu.addSeparator()
        
        # Task management
        self._add_menu_item(terminal_menu, "Show Running Tasks...", "", "terminal.showRunningTasks")
        self._add_menu_item(terminal_menu, "Restart Running Task...", "", "terminal.restartTask")
        self._add_menu_item(terminal_menu, "Terminate Task...", "", "terminal.terminateTask")
        
        terminal_menu.addSeparator()
        
        # Configuration
        self._add_menu_item(terminal_menu, "Configure Tasks...", "", "terminal.configureTasks")
        self._add_menu_item(terminal_menu, "Configure Default Build Task...", "", "terminal.configureDefaultBuildTask")
        
    def _create_help_menu(self) -> None:
        """Create Help menu."""
        help_menu = self.addMenu("Help")
        
        # Commands
        self._add_menu_item(help_menu, "Show All Commands", "Ctrl+K", "help.showAllCommands")
        
        help_menu.addSeparator()
        
        # Learning
        self._add_menu_item(help_menu, "Editor Playground", "", "help.editorPlayground")
        self._add_menu_item(help_menu, "Open Walkthrough...", "", "help.walkthrough")
        
        help_menu.addSeparator()
        
        # Documentation
        self._add_menu_item(help_menu, "View License", "", "help.license")
        
        help_menu.addSeparator()
        
        # Developer tools
        self._add_menu_item(help_menu, "Toggle Developer Tools", "", "help.toggleDevTools")
        self._add_menu_item(help_menu, "Open Process Explorer", "", "help.processExplorer")
        
        help_menu.addSeparator()
        
        # Updates
        self._add_menu_item(help_menu, "Restart to Update", "", "help.restartToUpdate")
        
        help_menu.addSeparator()
        
        # About
        self._add_menu_item(help_menu, "About", "", "help.about")
        
    def _add_menu_item(self, menu: QMenu, label: str, shortcut: str, command_id: str) -> QAction:
        """Add a menu item with command registration."""
        action = QAction(label, self)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        action.setData(command_id)
        
        # Register command
        from .command_registry import Command
        command = Command(
            id=command_id,
            label=label,
            shortcut=shortcut,
            handler=lambda: self._execute_command(command_id),
            category="Menu"
        )
        self.command_registry.register(command)
        
        menu.addAction(action)
        return action
        
    def _add_checkable_menu_item(self, menu: QMenu, label: str, shortcut: str, command_id: str) -> QAction:
        """Add a checkable menu item."""
        action = QAction(label, self)
        action.setCheckable(True)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        action.setData(command_id)
        
        # Register command
        from .command_registry import Command
        command = Command(
            id=command_id,
            label=label,
            shortcut=shortcut,
            handler=lambda: self._execute_command(command_id),
            category="Menu"
        )
        self.command_registry.register(command)
        
        menu.addAction(action)
        return action
        
    def _execute_command(self, command_id: str) -> None:
        """Execute a command by ID."""
        self.command_registry.execute(command_id)
