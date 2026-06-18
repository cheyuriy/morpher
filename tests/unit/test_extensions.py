"""Tests for the extensibility hooks: custom actions, apply fns, postprocessors."""

import pytest

from morpher.dsl.operations import Operation, OperationType
from morpher.engine.actions import Action
from morpher.engine.registry import Registry
from morpher.errors import MorpherError
from morpher.model.values import Value, value_from_raw
from morpher.recipe import Recipe


def test_register_custom_pointer_action():
    class RepeatAction(Action):
        op_type = OperationType.POINTER
        op_name = "repeat"

        def __init__(self, times: int) -> None:
            self.times = times

        @classmethod
        def from_operation(cls, op: Operation, registry: Registry) -> "RepeatAction":
            return cls(int(op.args[0]) if op.args else 2)

        def run(self, value: Value, state) -> Value:
            return value.derive(value.value * self.times)

    reg = Registry()
    reg.register_action(RepeatAction)

    recipe = Recipe.build(source="take a . #repeat 3 . ^ string", registry=reg)
    out, _ = recipe.morph({"a": "ab"})
    assert out == {"a": "ababab"}


def test_cannot_shadow_builtin_name():
    class FakeFirst(Action):
        op_type = OperationType.POINTER
        op_name = "first"

        def run(self, value, state):
            return value

    with pytest.raises(MorpherError):
        Registry().register_action(FakeFirst)


def test_can_reuse_builtin_name_under_different_type():
    # "first" is a builtin POINTER op; a NAMING op named "first" is allowed.
    class FirstNaming(Action):
        op_type = OperationType.NAMING
        op_name = "first"

        def run(self, value, state):
            return value.rename("first")

    reg = Registry()
    reg.register_action(FirstNaming)  # must not raise
    assert reg.resolve_action(OperationType.NAMING, "first") is FirstNaming
    # The builtin pointer "first" is untouched.
    assert reg.resolve_action(OperationType.POINTER, "first") is not FirstNaming


def test_custom_apply_function_via_recipe():
    reg = Registry()
    reg.register_apply("triple", lambda x: x * 3)
    recipe = Recipe.build(source="take n . !apply triple . ^ integer", registry=reg)
    out, _ = recipe.morph({"n": 4})
    assert out == {"n": 12}


def test_unregistered_custom_op_raises_at_parse():
    with pytest.raises(MorpherError):
        Recipe.build(source="take a . #nonexistent . ^ string", registry=Registry())


def test_value_from_raw_used_by_custom_action():
    # Sanity: custom actions can build values with the public factory.
    v = value_from_raw("x", [1, 2])
    assert v.value == [1, 2]
