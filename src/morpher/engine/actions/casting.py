"""CASTING actions: ``cast``, ``cast_safe``, ``cast_default``, ``as_is``.

Each attaches a :class:`FinalType` and converts the datum; the executor decides
whether to persist the result to output.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from morpher.engine.actions.base import CastingAction
from morpher.errors import BindError, CastError
from morpher.model.final_type import FinalType
from morpher.model.values import Value

if TYPE_CHECKING:
    from morpher.dsl.operations import Operation
    from morpher.engine.registry import Registry


class CastAction(CastingAction):
    op_name = "cast"
    _is_safe = False
    _with_default = False

    def __init__(self, final_type: FinalType, default_value: Any = None) -> None:
        self.final_type = final_type
        self.default_value = default_value

    @classmethod
    def from_operation(cls, op: Operation, registry: Registry) -> CastAction:
        if not op.args:
            raise BindError(f"{cls.op_name} requires a type")
        return cls(FinalType.from_name(op.args[0]))

    def _cast(self, value: Value) -> Value:
        try:
            result = self.final_type.cast(
                value.value,
                is_safe=self._is_safe,
                with_default=self._with_default,
                default_value=self.default_value,
            )
        except Exception as exc:
            raise CastError(f"cannot cast {value.value!r} to {self.final_type.name}") from exc
        return value.derive(result)


class CastSafeAction(CastAction):
    op_name = "cast_safe"
    _is_safe = True
    _with_default = False


class CastDefaultAction(CastAction):
    op_name = "cast_default"
    _is_safe = True
    _with_default = True

    @classmethod
    def from_operation(cls, op: Operation, registry: Registry) -> CastDefaultAction:
        if not op.args:
            raise BindError("cast_default requires a type")
        final_type = FinalType.from_name(op.args[0])
        default: Any = None
        if len(op.args) > 1:
            raw = op.args[1]
            if len(raw) >= 2 and raw[0] == '"' and raw[-1] == '"':
                raw = raw[1:-1]
            # Best-effort coercion of the default to the target type.
            coerced = final_type.cast(raw, is_safe=True)
            default = coerced if coerced is not None else raw
        return cls(final_type, default)


class AsIsAction(CastingAction):
    op_name = "as_is"
    final_type = FinalType.AS_IS

    def _cast(self, value: Value) -> Value:
        return value
