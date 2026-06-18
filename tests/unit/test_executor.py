"""Unit tests for the executor and its strategy handling."""

import pytest

from morpher.dsl.parser import Parser
from morpher.engine.binder import bind_all
from morpher.engine.executor import execute
from morpher.engine.registry import Registry
from morpher.errors import ExecutionError
from morpher.model.final_type import FinalType
from morpher.settings import Settings


def run(source: str, data: dict, **strategy):
    reg = Registry()
    instrs, _ = Parser(reg.resolve_custom_operation).parse(source)
    bound = bind_all(instrs, reg)
    return execute(bound, data, Settings.merge(overrides=strategy), reg)


def run_with_registry(source: str, data: dict, reg: Registry, **strategy):
    instrs, _ = Parser(reg.resolve_custom_operation).parse(source)
    bound = bind_all(instrs, reg)
    return execute(bound, data, Settings.merge(overrides=strategy), reg)


def test_basic_cast_and_schema():
    out, schema = run("take id . ^ integer", {"id": "5"})
    assert out == {"id": 5}
    assert schema.fields == {"id": FinalType.INTEGER}


def test_drop_excludes_field():
    out, _ = run("drop x\ntake y . ^ string", {"x": 1, "y": "k"})
    assert out == {"y": "k"}


def test_naming_creates_virtual_then_take():
    # The naming action must be terminal for a virtual field to be created.
    src = "take a . @ alias v\ntake v . ^ string"
    out, _ = run(src, {"a": "hi"})
    assert out == {"v": "hi"}


def test_flatten_split_then_take():
    src = "take addr . !flatten . @ split\ntake addr_city . ^ string"
    out, _ = run(src, {"addr": {"city": "NYC", "zip": "10001"}})
    assert out == {"addr_city": "NYC"}


def test_as_is_keeps_structure():
    out, schema = run("take obj . ^ as_is", {"obj": {"a": 1, "b": [2, 3]}})
    assert out == {"obj": {"a": 1, "b": [2, 3]}}
    assert schema.fields == {"obj": FinalType.AS_IS}


def test_absent_use_absent_skips_output():
    out, _ = run("take missing . ^ string", {"present": 1})
    assert out == {}


def test_absent_panic_raises():
    with pytest.raises(ExecutionError):
        run("take missing . ^ string", {"present": 1}, absent_input_fields_strategy="panic")


def test_output_collision_rewrite():
    src = "take a . @ alias k . ^ string\ntake b . @ alias k . ^ string"
    out, _ = run(src, {"a": "1", "b": "2"})
    assert out == {"k": "2"}  # last wins


def test_output_collision_first_only():
    src = "take a . @ alias k . ^ string\ntake b . @ alias k . ^ string"
    out, _ = run(src, {"a": "1", "b": "2"}, output_name_collisions_strategy="first_only")
    assert out == {"k": "1"}


def test_output_collision_panic():
    src = "take a . @ alias k . ^ string\ntake b . @ alias k . ^ string"
    with pytest.raises(ExecutionError):
        run(src, {"a": "1", "b": "2"}, output_name_collisions_strategy="panic")


def test_output_collision_rewrite_warning(caplog):
    import logging

    src = "take a . @ alias k . ^ string\ntake b . @ alias k . ^ string"
    with caplog.at_level(logging.WARNING, logger="morpher"):
        out, _ = run(src, {"a": "1", "b": "2"}, output_name_collisions_strategy="rewrite_warning")
    assert out == {"k": "2"}  # last wins, like rewrite
    assert any("rewritten" in r.message for r in caplog.records)


def test_output_collision_first_only_warning(caplog):
    import logging

    src = "take a . @ alias k . ^ string\ntake b . @ alias k . ^ string"
    with caplog.at_level(logging.WARNING, logger="morpher"):
        out, _ = run(
            src, {"a": "1", "b": "2"}, output_name_collisions_strategy="first_only_warning"
        )
    assert out == {"k": "1"}  # first kept, like first_only
    assert any("first-only" in r.message for r in caplog.records)


def test_virtual_collision_rewrite_warning(caplog):
    import logging

    src = "take a . @ alias dup\ntake b . @ alias dup"
    with caplog.at_level(logging.WARNING, logger="morpher"):
        run(
            src,
            {"a": "1", "b": "2"},
            virtual_name_collisions_strategy="rewrite_warning",
            virtual_fields_creation_strategy="always_with_naming_action",
        )
    assert any("rewritten" in r.message for r in caplog.records)


def test_virtual_collision_panic():
    # always_with_naming_action makes every alias write to virtual metadata,
    # so the second `dup` collides with the first.
    src = "take a . @ alias dup\ntake b . @ alias dup"
    with pytest.raises(ExecutionError):
        run(
            src,
            {"a": "1", "b": "2"},
            virtual_name_collisions_strategy="panic",
            virtual_fields_creation_strategy="always_with_naming_action",
        )


def test_source_finalize_at_finish():
    out, schema = run(
        "take a . ^ integer", {"a": "1", "b": "keep"}, source_field_strategy="finalize_at_finish"
    )
    assert out == {"a": 1, "b": "keep"}
    assert schema.fields["b"] is FinalType.AS_IS


def test_source_finalize_at_start_with_drop():
    out, _ = run(
        "drop b\ntake a . ^ integer",
        {"a": "1", "b": "x"},
        source_field_strategy="finalize_at_start",
    )
    assert out == {"a": 1}


def test_source_auto_drop_default():
    out, _ = run("take a . ^ integer", {"a": "1", "b": "x"})
    assert out == {"a": 1}


def test_null_passthrough_through_pipeline():
    out, _ = run("take a . #first . ^ string", {"a": None})
    assert out == {"a": None}


def test_cast_safe_failure_yields_null():
    out, _ = run("take a . ^ cast_safe integer", {"a": "not-a-number"})
    assert out == {"a": None}


def test_cast_default_failure_yields_default():
    out, _ = run("take a . ^ cast_default integer 99", {"a": "nope"})
    assert out == {"a": 99}


def test_strict_cast_failure_raises_with_cursor():
    with pytest.raises(ExecutionError) as exc_info:
        run("take a . ^ integer", {"a": "nope"})
    assert "instruction" in str(exc_info.value)


def test_apply_function_used():
    reg = Registry()
    reg.register_apply("shout", lambda s: s.upper() + "!")
    out, _ = run_with_registry("take a . !apply shout . ^ string", {"a": "hi"}, reg)
    assert out == {"a": "HI!"}
