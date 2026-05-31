"""
ui/navigation.py
=================
Navigation state model and bounded history stack.

NavState            — snapshot of a single navigation entry
NavigationHistory   — deque-backed history enabling back-navigation
"""



from collections import deque
from dataclasses import dataclass
from typing import Any, Deque, Optional


@dataclass
class NavState:
    """Represents a single entry in the navigation history."""
    page_index: int
    page_label: str
    context:    Any = None   # e.g. domain string or SimulationMeta id


class NavigationHistory:
    """
    A bounded history stack that enables back-navigation.

    The WorkspaceStack pushes a NavState on every intentional navigation
    event.  The header's back-button pops it to restore the previous view.
    """

    MAX_DEPTH = 50

    def __init__(self) -> None:
        self._stack: Deque[NavState] = deque(maxlen=self.MAX_DEPTH)

    def push(self, state: NavState) -> None:
        self._stack.append(state)

    def pop(self) -> Optional[NavState]:
        if len(self._stack) > 1:
            self._stack.pop()        # discard current
            return self._stack[-1]   # return previous
        return None

    def current(self) -> Optional[NavState]:
        return self._stack[-1] if self._stack else None

    def can_go_back(self) -> bool:
        return len(self._stack) > 1

    def clear(self) -> None:
        self._stack.clear()
