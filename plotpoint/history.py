"""Undo / redo using document snapshots (memento pattern).

Every undoable change is applied to a *copy* of the document. Only if the
change succeeds does the previous document go onto the undo stack, so a
rejected change leaves both the document and the history untouched. A
compound change (for example a table commit that edits ten cells) is exactly
one undo step. Snapshots are small: the image is never part of the document.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .model import Document

MAX_HISTORY = 200


@dataclass
class History:
    undo_stack: list[Document] = field(default_factory=list)
    redo_stack: list[Document] = field(default_factory=list)

    @property
    def can_undo(self) -> bool:
        return bool(self.undo_stack)

    @property
    def can_redo(self) -> bool:
        return bool(self.redo_stack)

    def push(self, previous: Document) -> None:
        """Store the document as it was before a successful change.

        The caller must not mutate ``previous`` afterwards (it has been replaced
        by an edited copy).
        """
        self.undo_stack.append(previous)
        if len(self.undo_stack) > MAX_HISTORY:
            del self.undo_stack[0]
        self.redo_stack.clear()

    def undo(self, current: Document) -> Document | None:
        if not self.undo_stack:
            return None
        self.redo_stack.append(current)
        return self.undo_stack.pop()

    def redo(self, current: Document) -> Document | None:
        if not self.redo_stack:
            return None
        self.undo_stack.append(current)
        return self.redo_stack.pop()

    def clear(self) -> None:
        self.undo_stack.clear()
        self.redo_stack.clear()
