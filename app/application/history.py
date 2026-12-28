"""Bounded snapshot history for immutable project editing."""
from __future__ import annotations
from dataclasses import dataclass
from app.domain.project import Project


@dataclass(frozen=True, slots=True)
class HistoryState:
    can_undo: bool
    can_redo: bool
    undo_depth: int
    redo_depth: int


class ProjectHistory:
    """Keep a bounded sequence of immutable Project snapshots.

    The initial project is the current state. Pushing after undo discards the
    redo branch. The history stores domain snapshots only, not UI objects.
    """

    def __init__(self, initial: Project, *, limit: int = 100) -> None:
        if not isinstance(initial, Project):
            raise TypeError("initial must be a Project")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")
        self._states = [initial]
        self._index = 0
        self._limit = limit

    @property
    def current(self) -> Project:
        return self._states[self._index]

    @property
    def state(self) -> HistoryState:
        return HistoryState(
            can_undo=self._index > 0,
            can_redo=self._index < len(self._states) - 1,
            undo_depth=self._index,
            redo_depth=len(self._states) - self._index - 1,
        )

    def push(self, project: Project) -> Project:
        if not isinstance(project, Project):
            raise TypeError("project must be a Project")
        if project.id != self.current.id:
            raise ValueError("Cannot add a snapshot from a different project")
        if project == self.current:
            return self.current
        del self._states[self._index + 1:]
        self._states.append(project)
        if len(self._states) > self._limit:
            overflow = len(self._states) - self._limit
            del self._states[:overflow]
        self._index = len(self._states) - 1
        return self.current

    def undo(self) -> Project:
        if self._index == 0:
            return self.current
        self._index -= 1
        return self.current

    def redo(self) -> Project:
        if self._index >= len(self._states) - 1:
            return self.current
        self._index += 1
        return self.current
