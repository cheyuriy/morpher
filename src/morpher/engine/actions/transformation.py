"""TRANSFORMATION actions: ``id``, ``extract``, ``flatten``, ``apply``,
``lower``, ``upper``.

All but ``id`` pass Null/Absent through (via
:class:`PassthroughTransformationAction`); ``id`` is the identity on any value.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import TYPE_CHECKING, Any

import jsonpath_ng

from morpher.engine.actions.base import PassthroughTransformationAction, TransformationAction
from morpher.errors import BindError
from morpher.model.values import ListValue, NullValue, ObjectValue, ScalarValue, Value

if TYPE_CHECKING:
    from morpher.dsl.operations import Operation
    from morpher.engine.registry import Registry
    from morpher.engine.state import MorphState


class IdAction(TransformationAction):
    op_name = "id"

    def run(self, value: Value, state: MorphState) -> Value:
        return value


class ExtractAction(PassthroughTransformationAction):
    op_name = "extract"

    def __init__(self, path: Any, raw_path: str) -> None:
        self.path = path
        self.raw_path = raw_path

    @classmethod
    def from_operation(cls, op: Operation, registry: Registry) -> ExtractAction:
        raw = "".join(op.args)
        if not raw:
            raise BindError("extract requires a JSONPath")
        try:
            path = jsonpath_ng.parse(raw)
        except Exception as exc:
            raise BindError(f"invalid JSONPath {raw!r}: {exc}") from exc
        return cls(path, raw)

    def _apply(self, value: Value, state: MorphState) -> Value:
        if not isinstance(value, ObjectValue):
            raise BindError(
                f"extract {self.raw_path!r} expects an object, got {type(value).__name__}"
            )
        matches = self.path.find(value.value)
        if not matches:
            return NullValue(
                actual_name=value.actual_name,
                origin_field=value.origin_field,
                virtual=value.virtual,
            )
        if len(matches) == 1:
            return value.derive(matches[0].value)
        return value.derive([m.value for m in matches])


class FlattenAction(PassthroughTransformationAction):
    op_name = "flatten"

    def _apply(self, value: Value, state: MorphState) -> Value:
        if not isinstance(value, ObjectValue):
            raise BindError(f"flatten expects an object, got {type(value).__name__}")
        elements: list[Value] = []
        for key, raw in value.value.items():
            child = value.derive(raw).rename(f"{value.actual_name}_{key}")
            elements.append(child)
        return ListValue(
            actual_name=value.actual_name,
            origin_field=value.origin_field,
            virtual=value.virtual,
            value=elements,
        )


class ApplyAction(PassthroughTransformationAction):
    op_name = "apply"

    def __init__(self, fn: Any, fn_name: str) -> None:
        self.fn = fn
        self.fn_name = fn_name

    @classmethod
    def from_operation(cls, op: Operation, registry: Registry) -> ApplyAction:
        if not op.args:
            raise BindError("apply requires a function name")
        name = op.args[0]
        fn = registry.resolve_apply(name)
        if fn is None:
            raise BindError(f"apply function {name!r} is not registered")
        return cls(fn, name)

    def _apply(self, value: Value, state: MorphState) -> Value:
        raw = self.fn(value.value)
        return value.derive(raw)


class _StringCaseAction(PassthroughTransformationAction):
    """Shared logic for lower/upper: only affects string scalars."""

    @abstractmethod
    def _transform(self, text: str) -> str: ...

    def _apply(self, value: Value, state: MorphState) -> Value:
        if isinstance(value, ScalarValue) and isinstance(value.value, str):
            return value.derive(self._transform(value.value))
        return value


class LowerAction(_StringCaseAction):
    op_name = "lower"

    def _transform(self, text: str) -> str:
        return text.lower()


class UpperAction(_StringCaseAction):
    op_name = "upper"

    def _transform(self, text: str) -> str:
        return text.upper()
