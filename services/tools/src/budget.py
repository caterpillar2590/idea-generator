import threading
from collections import defaultdict
from typing import DefaultDict

from .errors import ToolError


class RunBudget:
    """Caps pages fetched from the internet per run. Cache hits are free."""

    def __init__(self, max_pages: int):
        self.max_pages = max_pages
        self._n: DefaultDict[str, int] = defaultdict(int)
        self._lock = threading.Lock()

    def check(self, run_id) -> None:
        if run_id and self._n[run_id] >= self.max_pages:
            raise ToolError("budget_exceeded", f"run {run_id} used its {self.max_pages}-page budget", 429)

    def consume(self, run_id) -> None:
        if run_id:
            with self._lock:
                self._n[run_id] += 1

    def used(self, run_id) -> int:
        return self._n[run_id]
