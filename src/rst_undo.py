from __future__ import annotations
from typing import Any, Dict, List, Optional
from rst_state import RSTProject


class UndoManager:
    """Undo/Redo manager for RSTProject with UNDO_STOP re-entry guards."""

    def __init__(self, max_levels: int = 100) -> None:
        self.max_levels = max_levels
        self.undo_stack: List[Dict[str, Any]] = []
        self.redo_stack: List[Dict[str, Any]] = []
        self._saved_snapshot: Optional[Dict[str, Any]] = None
        self.undo_stop: bool = False

    def clear_undo_stacks(self, proj: RSTProject) -> None:
        self.undo_stack = [proj.to_snapshot()]
        self.redo_stack.clear()
        self._saved_snapshot = proj.to_snapshot()
        self.undo_stop = False
        proj.changed = 0

    def record_level(self, proj: RSTProject) -> None:
        if self.undo_stop:
            return
        snap = proj.to_snapshot()
        if self.undo_stack and self.undo_stack[-1] == snap:
            return
        self.undo_stack.append(snap)
        if len(self.undo_stack) > self.max_levels:
            self.undo_stack.pop(0)
        self.redo_stack.clear()
        proj.changed = 1 if snap != self._saved_snapshot else 0

    def mark_unedited(self, proj: RSTProject) -> None:
        self._saved_snapshot = proj.to_snapshot()
        proj.changed = 0

    def can_undo(self) -> bool:
        return len(self.undo_stack) > 1

    def can_redo(self) -> bool:
        return len(self.redo_stack) > 0

    def undo(self, proj: RSTProject) -> bool:
        if not self.can_undo() or self.undo_stop:
            return False
        self.undo_stop = True
        try:
            current = self.undo_stack.pop()
            self.redo_stack.append(current)
            target = self.undo_stack[-1]
            proj.restore_snapshot(target)
            proj.changed = 1 if target != self._saved_snapshot else 0
            return True
        finally:
            self.undo_stop = False

    def redo(self, proj: RSTProject) -> bool:
        if not self.can_redo() or self.undo_stop:
            return False
        self.undo_stop = True
        try:
            target = self.redo_stack.pop()
            self.undo_stack.append(target)
            proj.restore_snapshot(target)
            proj.changed = 1 if target != self._saved_snapshot else 0
            return True
        finally:
            self.undo_stop = False
