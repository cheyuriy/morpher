"""Registries for actions and apply-functions, plus custom-op resolution.

The :class:`Registry` maps ``(OperationType, name)`` to action classes and holds
the user functions usable by the ``apply`` transformation. It also synthesizes
lightweight :class:`Operation` marker classes for custom actions so the parser
can resolve ``unknown_<type>_op`` nodes (the parser stays decoupled from the
engine by receiving :meth:`Registry.resolve_custom_operation` as a callback).

A process-wide :data:`default_registry` is seeded with the built-ins; the module
functions :func:`register_action` / :func:`register_apply_function` mutate it.
"""

from __future__ import annotations

import datetime
from collections.abc import Callable
from typing import Any

from morpher.dsl.operations import Operation, OperationType, rule_to_op
from morpher.engine.actions import BUILTIN_ACTIONS, Action
from morpher.errors import MorpherError

# The JSON-compatible (+temporal) Python values that ``value_from_raw`` accepts;
# an ``apply`` function must return one of these so the result can be re-wrapped.
Raw = (
    None
    | bool
    | int
    | float
    | str
    | datetime.datetime
    | datetime.date
    | datetime.time
    | dict[str, "Raw"]
    | list["Raw"]
)

# The parameter stays ``Any`` (the user knows their field's concrete shape); only
# the return is constrained.
ApplyFunction = Callable[[Any], Raw]

# Grammar keywords that already have built-in rules, keyed by (type, name); a
# custom action may not shadow a builtin for the *same* operation type, but the
# same name is free under a different type.
_BUILTIN_OPS = {(op_cls.op_type, op_cls.full_op_name) for op_cls in rule_to_op.values()}


class Registry:
    """Holds action classes, apply functions, and custom-op markers."""

    def __init__(self) -> None:
        self._actions: dict[tuple[OperationType, str], type[Action]] = {}
        self._apply: dict[str, ApplyFunction] = {}
        self._custom_ops: dict[tuple[OperationType, str], type[Operation]] = {}
        for action_cls in BUILTIN_ACTIONS:
            self._actions[(action_cls.op_type, action_cls.op_name)] = action_cls

    # --- actions ------------------------------------------------------------

    def register_action(self, action_cls: type[Action]) -> None:
        """Register a custom action class (extension point #1)."""
        op_type = action_cls.op_type
        name = action_cls.op_name
        if (op_type, name) in _BUILTIN_OPS:
            raise MorpherError(
                f"cannot register custom action with built-in name {name!r} "
                f"for operation type {op_type.name}"
            )
        self._actions[(op_type, name)] = action_cls
        # Synthesize an Operation marker so the parser can resolve it.
        marker = type(
            f"Custom{name.title()}Op",
            (Operation,),
            {"op_type": op_type, "full_op_name": name},
        )
        self._custom_ops[(op_type, name)] = marker

    def resolve_action(self, op_type: OperationType, name: str) -> type[Action] | None:
        return self._actions.get((op_type, name))

    def resolve_custom_operation(self, op_type: OperationType, name: str) -> type[Operation] | None:
        """Parser callback: marker class for a registered custom op, or None."""
        return self._custom_ops.get((op_type, name))

    # --- apply functions ----------------------------------------------------

    def register_apply(self, name: str, fn: ApplyFunction) -> None:
        """Register a function usable by the ``apply`` action (extension #2)."""
        self._apply[name] = fn

    def resolve_apply(self, name: str) -> ApplyFunction | None:
        return self._apply.get(name)


default_registry = Registry()


def register_action(action_cls: type[Action]) -> None:
    """Register a custom action on the process-wide registry."""
    default_registry.register_action(action_cls)


def register_apply_function(name: str, fn: ApplyFunction) -> None:
    """Register an apply function on the process-wide registry."""
    default_registry.register_apply(name, fn)
