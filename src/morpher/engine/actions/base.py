"""Base classes for executable actions.

An :class:`Action` is built from a parsed :class:`~morpher.dsl.operations.Operation`
via :meth:`Action.from_operation` (where argument validation/binding happens) and
later executed by the engine. ``run`` is a *pure* transform of the in-flight
:class:`~morpher.model.values.Value`; actions never mutate a value in place.

The per-category bases (:class:`InputAction`, :class:`PointerAction`,
:class:`TransformationAction`, :class:`NamingAction`, :class:`CastingAction`) set
``op_type`` once so concrete actions don't repeat it, and carry the behaviour
shared within a category (Null/Absent passthrough, virtual-field expansion, the
cast contract).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, ClassVar

from morpher.dsl.operations import OperationType
from morpher.model.values import AbsentValue, NullValue, Value

if TYPE_CHECKING:
    from morpher.dsl.operations import Operation
    from morpher.engine.registry import Registry
    from morpher.engine.state import MorphState
    from morpher.model.final_type import FinalType


class Action(ABC):
    """Base class for all executable actions."""

    op_type: ClassVar[OperationType]
    op_name: ClassVar[str]

    @classmethod
    def from_operation(cls, op: Operation, registry: Registry) -> Action:
        """Build an action from a parsed operation (no-arg by default)."""
        return cls()

    @abstractmethod
    def run(self, value: Value, state: MorphState) -> Value:
        """Return the transformed value (never mutate the input)."""

    @property
    def is_naming(self) -> bool:
        return self.op_type is OperationType.NAMING

    @property
    def is_casting(self) -> bool:
        return self.op_type is OperationType.CASTING


class _PassthroughAction(Action):
    """Base for actions that return Null/Absent unchanged before transforming."""

    def run(self, value: Value, state: MorphState) -> Value:
        if isinstance(value, (NullValue, AbsentValue)):
            return value
        return self._apply(value, state)

    @abstractmethod
    def _apply(self, value: Value, state: MorphState) -> Value: ...


class InputAction(Action):
    """Base for INPUT actions (``take`` / ``drop``); resolved by the executor."""

    op_type = OperationType.INPUT


class PointerAction(_PassthroughAction):
    """Base for POINTER actions; every pointer passes Null/Absent through."""

    op_type = OperationType.POINTER


class TransformationAction(Action):
    """Base for TRANSFORMATION actions."""

    op_type = OperationType.TRANSFORMATION


class PassthroughTransformationAction(TransformationAction, _PassthroughAction):
    """A TRANSFORMATION action that passes Null/Absent through (all but ``id``)."""


class NamingAction(Action):
    """Base for NAMING actions.

    ``run`` renames the in-flight value. ``virtual_entries`` tells the executor
    which virtual fields to persist (one per name by default; ``split`` expands
    a list into several).
    """

    op_type = OperationType.NAMING

    def virtual_entries(self, value: Value) -> dict[str, Value]:
        return {value.actual_name: value}


class CastingAction(Action):
    """Base for CASTING actions; exposes the chosen :class:`FinalType`."""

    op_type = OperationType.CASTING
    final_type: FinalType

    def run(self, value: Value, state: MorphState) -> Value:
        # Absent passes straight through so the executor skips it from output;
        # Null flows through cast (None -> None) and is written as None.
        if isinstance(value, AbsentValue):
            return value
        return self._cast(value)

    @abstractmethod
    def _cast(self, value: Value) -> Value: ...
