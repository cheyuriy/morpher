"""NAMING actions: ``alias``, ``prefix``, ``suffix``, ``split``.

Each only renames the in-flight value; the executor decides whether to persist a
virtual field. ``split`` expands a list into one virtual entry per element.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from morpher.engine.actions.base import NamingAction
from morpher.errors import BindError
from morpher.model.values import ListValue, Value

if TYPE_CHECKING:
    from morpher.dsl.operations import Operation
    from morpher.engine.registry import Registry
    from morpher.engine.state import MorphState


class AliasAction(NamingAction):
    op_name = "alias"

    def __init__(self, name: str | None) -> None:
        self.name = name

    @classmethod
    def from_operation(cls, op: Operation, registry: Registry) -> AliasAction:
        return cls(op.args[0] if op.args else None)

    def run(self, value: Value, state: MorphState) -> Value:
        return value.rename(self.name) if self.name else value


class PrefixAction(NamingAction):
    op_name = "prefix"

    def __init__(self, prefix: str) -> None:
        self.prefix = prefix

    @classmethod
    def from_operation(cls, op: Operation, registry: Registry) -> PrefixAction:
        if not op.args:
            raise BindError("prefix requires a value")
        return cls(op.args[0])

    def run(self, value: Value, state: MorphState) -> Value:
        return value.rename(f"{self.prefix}{value.actual_name}")


class SuffixAction(NamingAction):
    op_name = "suffix"

    def __init__(self, suffix: str) -> None:
        self.suffix = suffix

    @classmethod
    def from_operation(cls, op: Operation, registry: Registry) -> SuffixAction:
        if not op.args:
            raise BindError("suffix requires a value")
        return cls(op.args[0])

    def run(self, value: Value, state: MorphState) -> Value:
        return value.rename(f"{value.actual_name}{self.suffix}")


class SplitAction(NamingAction):
    op_name = "split"

    def run(self, value: Value, state: MorphState) -> Value:
        # The in-flight value is unchanged; the expansion happens in
        # virtual_entries when the executor persists virtual fields.
        return value

    def virtual_entries(self, value: Value) -> dict[str, Value]:
        if not isinstance(value, ListValue):
            raise BindError(f"split expects a list, got {type(value).__name__}")
        # Names are 1-based ($1, $2, ...); a later `take` can omit the suffix
        # when element names are already unique.
        return {
            f"{element.actual_name}${i}": element for i, element in enumerate(value.value, start=1)
        }
