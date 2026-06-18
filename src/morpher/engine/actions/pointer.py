"""POINTER actions: ``full``, ``partial``, ``first``, ``last``, ``nth``.

Each narrows the in-flight value to a sub-value (or Null when out of range) and,
via :class:`PointerAction`, passes Null/Absent straight through.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import TYPE_CHECKING

from morpher.engine.actions.base import PointerAction
from morpher.errors import BindError
from morpher.model.values import ListValue, NullValue, ObjectValue, Value

if TYPE_CHECKING:
    from morpher.dsl.operations import Operation
    from morpher.engine.registry import Registry
    from morpher.engine.state import MorphState


class FullAction(PointerAction):
    op_name = "full"

    def _apply(self, value: Value, state: MorphState) -> Value:
        return value


class PartialAction(PointerAction):
    op_name = "partial"

    def __init__(self, fields: tuple[str, ...]) -> None:
        self.fields = fields

    @classmethod
    def from_operation(cls, op: Operation, registry: Registry) -> PartialAction:
        if not op.args:
            raise BindError("partial requires at least one field name")
        return cls(tuple(op.args))

    def _apply(self, value: Value, state: MorphState) -> Value:
        if not isinstance(value, ObjectValue):
            raise BindError(f"partial expects an object, got {type(value).__name__}")
        if not value.value:
            return NullValue(
                actual_name=value.actual_name,
                origin_field=value.origin_field,
                virtual=value.virtual,
            )
        kept = {k: v for k, v in value.value.items() if k in self.fields}
        return value.derive(kept)


class _ListIndexAction(PointerAction):
    """Shared logic for first/last/nth: pick one element or Null."""

    @abstractmethod
    def _pick_index(self, length: int) -> int | None: ...

    def _apply(self, value: Value, state: MorphState) -> Value:
        if not isinstance(value, ListValue):
            raise BindError(f"{self.op_name} expects a list, got {type(value).__name__}")
        items = value.value
        idx = self._pick_index(len(items))
        if idx is None or not (0 <= idx < len(items)):
            return NullValue(
                actual_name=value.actual_name,
                origin_field=value.origin_field,
                virtual=value.virtual,
            )
        return value.derive(items[idx])


class FirstAction(_ListIndexAction):
    op_name = "first"

    def _pick_index(self, length: int) -> int | None:
        return 0


class LastAction(_ListIndexAction):
    op_name = "last"

    def _pick_index(self, length: int) -> int | None:
        return length - 1


class NthAction(_ListIndexAction):
    op_name = "nth"

    def __init__(self, n: int) -> None:
        # The DSL uses 1-based indexing (spec: "starting from 1").
        self.n = n

    @classmethod
    def from_operation(cls, op: Operation, registry: Registry) -> NthAction:
        if not op.args:
            raise BindError("nth requires an index")
        try:
            n = int(op.args[0])
        except ValueError as exc:
            raise BindError(f"nth index must be an integer, got {op.args[0]!r}") from exc
        return cls(n)

    def _pick_index(self, length: int) -> int | None:
        if self.n >= 1:
            return self.n - 1
        if self.n < 0:  # allow negative indexing from the end
            return length + self.n
        return None  # n == 0 is out of range for 1-based indexing
