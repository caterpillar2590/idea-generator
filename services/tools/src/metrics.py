import threading
from collections import defaultdict


class Metrics:
    def __init__(self):
        self._c, self._lock = defaultdict(int), threading.Lock()

    def inc(self, name: str, n: int = 1, **labels) -> None:
        key = (name, tuple(sorted(labels.items())))
        with self._lock:
            self._c[key] += n

    def get(self, name: str, **labels) -> int:
        return self._c[(name, tuple(sorted(labels.items())))]

    def render(self) -> str:
        lines = []
        for (name, labels), v in sorted(self._c.items()):
            lab = ",".join(f'{k}="{val}"' for k, val in labels)
            lines.append(f"{name}{{{lab}}} {v}" if lab else f"{name} {v}")
        return "\n".join(lines) + "\n"
