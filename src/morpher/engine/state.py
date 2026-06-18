"""Mutable execution state and the debugging cursor.

``MorphState`` holds the four metadata stores:

* ``input_metadata`` — top-level input fields, wrapped as :class:`Value`.
* ``virtual_metadata`` — virtual fields created by NAMING actions.
* ``output_metadata`` — fields destined for the output, as :class:`FinalValue`.
* ``dropped_fields`` — names removed via ``drop``.

``Value`` objects are immutable; the executor is the single owner that mutates
these dicts. The ``Cursor`` records where execution is for error reporting and
points back into the ``.morph`` source when a position is available.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from morpher.dsl.position import SourcePosition
from morpher.errors import ExecutionError
from morpher.model.schema import OutputMetadata
from morpher.model.values import Value, value_from_raw

# Metadata stores keyed by field name. Input/virtual hold in-flight Values;
# OutputMetadata (defined in model.schema) holds cast FinalValues.
InputMetadata = dict[str, Value]
VirtualMetadata = dict[str, Value]


@dataclass
class Cursor:
    """Tracks the currently executing instruction/action for diagnostics."""

    instruction_index: int = 0
    action_index: int = 0
    action_name: str = ""
    position: SourcePosition | None = None

    def __str__(self) -> str:
        loc = f", {self.position}" if self.position is not None else ""
        # Indices are stored 0-based (natural for the executor loops) but shown
        # 1-based so diagnostics agree with SourcePosition's 1-based lines.
        return (
            f"instruction {self.instruction_index + 1}, "
            f"action {self.action_index + 1} ({self.action_name or '?'}){loc}"
        )


@dataclass
class MorphState:
    """All state carried through a single morph run."""

    current_value: Value | None = None
    input_metadata: InputMetadata = field(default_factory=dict)
    virtual_metadata: VirtualMetadata = field(default_factory=dict)
    output_metadata: OutputMetadata = field(default_factory=dict)
    dropped_fields: list[str] = field(default_factory=list)
    cursor: Cursor = field(default_factory=Cursor)

    @classmethod
    def from_input(cls, data: dict[str, Any]) -> MorphState:
        """Initialise input metadata from a raw input dictionary."""
        if not isinstance(data, dict):
            raise ExecutionError(f"input record must be a dict (object), got {type(data).__name__}")
        input_metadata = {name: value_from_raw(name, raw) for name, raw in data.items()}
        return cls(input_metadata=input_metadata)
