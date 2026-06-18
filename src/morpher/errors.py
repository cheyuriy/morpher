"""Exception hierarchy for morpher.

All errors raised by morpher derive from :class:`MorpherError`, so callers can
catch the whole family with a single ``except``. Errors that occur while
executing a recipe carry an optional :class:`~morpher.engine.state.Cursor` so the
message can point back into the ``.morph`` file.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from morpher.engine.state import Cursor


class MorpherError(Exception):
    """Base class for every error raised by morpher."""


class ParseError(MorpherError):
    """Raised when a ``.morph`` source cannot be parsed."""


class InstructionError(MorpherError):
    """Raised when an instruction violates the structural rules of the DSL."""


class SettingsError(MorpherError):
    """Raised when configuration/settings are invalid."""


class BindError(MorpherError):
    """Raised while compiling parsed operations into executable actions."""


class ExecutionError(MorpherError):
    """Raised while running a recipe against input data.

    Carries an optional cursor pointing at the offending action so the message
    can reference the originating ``.morph`` location.
    """

    def __init__(self, message: str, cursor: Cursor | None = None) -> None:
        self.cursor = cursor
        if cursor is not None:
            message = f"{message} (at {cursor})"
        super().__init__(message)


class CastError(ExecutionError):
    """Raised when a strict cast fails."""


class IOFormatError(MorpherError):
    """Raised for unknown or unsupported file formats."""
