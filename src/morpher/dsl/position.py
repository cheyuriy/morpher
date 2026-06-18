"""Source-text locations.

:class:`SourcePosition` points back into the original ``.morph`` text. It is
attached to parsed operations and threaded into diagnostics (the engine's
``Cursor`` and ``BindError``), so it lives in its own module rather than being
owned by any single consumer.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourcePosition:
    """A location in the source ``.morph`` text (1-based line/column)."""

    line: int | None = None
    column: int | None = None

    def __str__(self) -> str:
        if self.line is None:
            return "unknown position"
        col = "" if self.column is None else f":{self.column}"
        return f"line {self.line}{col}"
