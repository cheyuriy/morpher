"""INPUT actions: ``take`` and ``drop``.

Both only carry the target field name; the executor owns the metadata stores and
performs the actual resolution, so their ``run`` is never called directly.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from morpher.engine.actions.base import InputAction
from morpher.errors import BindError
from morpher.model.values import Value

if TYPE_CHECKING:
    from morpher.dsl.operations import Operation
    from morpher.engine.registry import Registry
    from morpher.engine.state import MorphState


class TakeAction(InputAction):
    op_name = "take"

    def __init__(self, name: str) -> None:
        self.name = name

    @classmethod
    def from_operation(cls, op: Operation, registry: Registry) -> TakeAction:
        if not op.args:
            raise BindError("take requires a field name")
        return cls(op.args[0])

    def run(self, value: Value, state: MorphState) -> Value:
        # Resolution happens in the executor (it owns the metadata stores).
        raise RuntimeError("TakeAction.run is handled by the executor")


class DropAction(InputAction):
    op_name = "drop"

    def __init__(self, name: str) -> None:
        self.name = name

    @classmethod
    def from_operation(cls, op: Operation, registry: Registry) -> DropAction:
        if not op.args:
            raise BindError("drop requires a field name")
        return cls(op.args[0])

    def run(self, value: Value, state: MorphState) -> Value:
        raise RuntimeError("DropAction.run is handled by the executor")
