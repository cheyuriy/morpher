"""Unit tests for individual actions (in isolation from the executor)."""

import pytest

from morpher.engine.actions import (
    ExtractAction,
    FirstAction,
    FlattenAction,
    LastAction,
    LowerAction,
    NthAction,
    PartialAction,
    PrefixAction,
    SplitAction,
    SuffixAction,
    UpperAction,
)
from morpher.engine.registry import Registry
from morpher.errors import BindError
from morpher.model.values import (
    AbsentValue,
    ListValue,
    NullValue,
    ObjectValue,
    ScalarValue,
    value_from_raw,
)

REG = Registry()


def make_op(*args):
    from morpher.dsl.operations import Operation

    return Operation(args=tuple(args))


def test_partial_keeps_named_fields():
    action = PartialAction(("a", "b"))
    v = value_from_raw("o", {"a": 1, "b": 2, "c": 3})
    out = action.run(v, None)
    assert isinstance(out, ObjectValue)
    assert out.value == {"a": 1, "b": 2}


def test_partial_empty_object_returns_null():
    action = PartialAction(("a",))
    out = action.run(value_from_raw("o", {}), None)
    assert isinstance(out, NullValue)


def test_first_last_nth():
    v = value_from_raw("l", [10, 20, 30])
    assert FirstAction().run(v, None).value == 10
    assert LastAction().run(v, None).value == 30
    assert NthAction(2).run(v, None).value == 20  # 1-based


def test_nth_out_of_range_returns_null():
    v = value_from_raw("l", [1, 2])
    assert isinstance(NthAction(9).run(v, None), NullValue)


def test_first_on_empty_list_returns_null():
    assert isinstance(FirstAction().run(value_from_raw("l", []), None), NullValue)


def test_pointer_passthrough_null_absent():
    assert isinstance(FirstAction().run(NullValue(actual_name="x"), None), NullValue)
    assert isinstance(FirstAction().run(AbsentValue(actual_name="x"), None), AbsentValue)


def test_extract_single_and_multi():
    v = value_from_raw("o", {"a": {"b": 5}})
    out = ExtractAction.from_operation(make_op("$.a.b"), REG).run(v, None)
    assert out.value == 5

    v2 = value_from_raw("o", {"items": [{"x": 1}, {"x": 2}]})
    multi = ExtractAction.from_operation(make_op("$.items[*].x"), REG).run(v2, None)
    assert isinstance(multi, ListValue)
    assert multi.value == [1, 2]


def test_extract_no_match_returns_null():
    v = value_from_raw("o", {"a": 1})
    out = ExtractAction.from_operation(make_op("$.missing"), REG).run(v, None)
    assert isinstance(out, NullValue)


def test_flatten():
    v = value_from_raw("addr", {"city": "NYC", "zip": "10001"})
    out = FlattenAction().run(v, None)
    assert isinstance(out, ListValue)
    names = {el.actual_name for el in out.value}
    assert names == {"addr_city", "addr_zip"}


def test_lower_upper_only_strings():
    s = value_from_raw("s", "HeLLo")
    assert LowerAction().run(s, None).value == "hello"
    assert UpperAction().run(s, None).value == "HELLO"
    # non-strings pass through unchanged
    n = value_from_raw("n", 5)
    assert UpperAction().run(n, None).value == 5


def test_prefix_suffix_rename():
    v = value_from_raw("name", 1)
    assert PrefixAction("p_").run(v, None).actual_name == "p_name"
    assert SuffixAction("_x").run(v, None).actual_name == "name_x"


def test_split_virtual_entries_one_based():
    v = ListValue(
        actual_name="items",
        value=[value_from_raw("items", "a"), value_from_raw("items", "b")],
    )
    entries = SplitAction().virtual_entries(v)
    assert set(entries) == {"items$1", "items$2"}


def test_apply_requires_registered_function():
    with pytest.raises(BindError):
        from morpher.engine.actions import ApplyAction

        ApplyAction.from_operation(make_op("missing_fn"), REG)


def test_apply_runs_registered_function():
    from morpher.engine.actions import ApplyAction

    reg = Registry()
    reg.register_apply("double", lambda x: x * 2)
    action = ApplyAction.from_operation(make_op("double"), reg)
    assert action.run(value_from_raw("n", 21), None).value == 42


def test_nth_non_int_raises_bind_error():
    with pytest.raises(BindError):
        NthAction.from_operation(make_op("abc"), REG)


def test_partial_on_non_object_raises():
    with pytest.raises(BindError):
        PartialAction(("a",)).run(value_from_raw("s", "x"), None)


def test_scalar_value_type_preserved_on_derive():
    v = value_from_raw("n", 5)
    assert isinstance(v, ScalarValue)
