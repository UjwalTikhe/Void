"""Central command registry for IDE topbar.

Provides a unified system for commands, keyboard shortcuts, and menu actions.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional
from dataclasses import dataclass, field
from PyQt6.QtGui import QKeySequence
from PyQt6.QtCore import QObject, pyqtSignal


@dataclass
class Command:
    """Represents a single command in the IDE."""
    
    id: str
    label: str
    shortcut: Optional[str] = None
    handler: Optional[Callable] = None
    enabled: bool = True
    visible: bool = True
    icon: Optional[str] = None
    category: str = "General"
    description: str = ""
    
    def __post_init__(self):
        """Convert shortcut string to QKeySequence if provided."""
        if self.shortcut and isinstance(self.shortcut, str):
            self.key_sequence = QKeySequence(self.shortcut)
        else:
            self.key_sequence = None


class CommandRegistry(QObject):
    """Central registry for all IDE commands."""
    
    command_changed = pyqtSignal(str)  # Signal when command state changes
    command_executed = pyqtSignal(str)  # Signal when command is executed
    
    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._commands: Dict[str, Command] = {}
        self._categories: Dict[str, List[str]] = {}
        
    def register(self, command: Command) -> None:
        """Register a new command."""
        self._commands[command.id] = command
        
        # Add to category
        if command.category not in self._categories:
            self._categories[command.category] = []
        if command.id not in self._categories[command.category]:
            self._categories[command.category].append(command.id)
    
    def unregister(self, command_id: str) -> None:
        """Unregister a command."""
        if command_id in self._commands:
            command = self._commands[command_id]
            # Remove from category
            if command.category in self._categories:
                self._categories[command.category].remove(command_id)
            del self._commands[command_id]
    
    def get(self, command_id: str) -> Optional[Command]:
        """Get a command by ID."""
        return self._commands.get(command_id)
    
    def execute(self, command_id: str) -> bool:
        """Execute a command by ID."""
        command = self.get(command_id)
        if command and command.handler and command.enabled:
            command.handler()
            self.command_executed.emit(command_id)
            return True
        return False
    
    def set_enabled(self, command_id: str, enabled: bool) -> None:
        """Set command enabled state."""
        command = self.get(command_id)
        if command and command.enabled != enabled:
            command.enabled = enabled
            self.command_changed.emit(command_id)
    
    def set_visible(self, command_id: str, visible: bool) -> None:
        """Set command visibility."""
        command = self.get(command_id)
        if command and command.visible != visible:
            command.visible = visible
            self.command_changed.emit(command_id)
    
    def get_all(self) -> List[Command]:
        """Get all registered commands."""
        return list(self._commands.values())
    
    def get_by_category(self, category: str) -> List[Command]:
        """Get all commands in a category."""
        command_ids = self._categories.get(category, [])
        return [self._commands[cid] for cid in command_ids if cid in self._commands]
    
    def search(self, query: str) -> List[Command]:
        """Search commands by label or description."""
        query = query.lower()
        results = []
        for command in self._commands.values():
            if (query in command.label.lower() or 
                query in command.description.lower() or
                query in command.id.lower()):
                results.append(command)
        return results
    
    def get_shortcut(self, command_id: str) -> Optional[QKeySequence]:
        """Get keyboard shortcut for a command."""
        command = self.get(command_id)
        return command.key_sequence if command else None
    
    def find_by_shortcut(self, key_sequence: QKeySequence) -> Optional[Command]:
        """Find command by keyboard shortcut."""
        for command in self._commands.values():
            if command.key_sequence and command.key_sequence == key_sequence:
                return command
        return None


# Global command registry instance
_global_registry: Optional[CommandRegistry] = None


def get_global_registry() -> CommandRegistry:
    """Get the global command registry instance."""
    global _global_registry
    if _global_registry is None:
        _global_registry = CommandRegistry()
    return _global_registry
