"""Unit tests for the internal value hierarchy."""

import datetime

import pytest

from morpher.model.values import (
    AbsentValue,
    ListValue,
    NullValue,
    ObjectValue,
    ScalarType,
    ScalarValue,
    value_from_raw,
)


def test_bool_is_not_int():
    """The classic Python trap: bool must be checked before int."""
    v = value_from_raw("flag", True)
    assert isinstance(v, ScalarValue)
    assert v.scalar_type is ScalarType.BOOLEAN
    assert v.value is True


@pytest.mark.parametrize(
    ("raw", "expected_type", "scalar"),
    [
        (5, ScalarValue, ScalarType.INTEGER),
        (1.5, ScalarValue, ScalarType.FLOAT),
        ("hi", ScalarValue, ScalarType.STRING),
        (datetime.datetime(2020, 1, 1), ScalarValue, ScalarType.DATETIME),
        (datetime.date(2020, 1, 1), ScalarValue, ScalarType.DATE),
        (datetime.time(12, 30), ScalarValue, ScalarType.TIME),
    ],
)
def test_scalar_dispatch(raw, expected_type, scalar):
    v = value_from_raw("f", raw)
    assert isinstance(v, expected_type)
    assert v.scalar_type is scalar


def test_container_and_null_dispatch():
    assert isinstance(value_from_raw("o", {"a": 1}), ObjectValue)
    assert isinstance(value_from_raw("l", [1, 2]), ListValue)
    assert isinstance(value_from_raw("l", (1, 2)), ListValue)
    assert isinstance(value_from_raw("n", None), NullValue)


def test_unsupported_type_raises():
    with pytest.raises(TypeError):
        value_from_raw("bad", object())


def test_names_default_to_original():
    v = value_from_raw("name", 1)
    assert v.actual_name == "name"
    assert v.origin_field == "name"
    assert v.virtual is False


def test_rename_preserves_origin_and_is_immutable():
    v = value_from_raw("name", 1)
    renamed = v.rename("other")
    assert renamed.actual_name == "other"
    assert renamed.origin_field == "name"
    # original untouched (frozen / copy semantics)
    assert v.actual_name == "name"


def test_derive_keeps_metadata_and_picks_subtype():
    parent = value_from_raw("items", [{"x": 1}], virtual=True)
    child = parent.derive({"x": 1})
    assert isinstance(child, ObjectValue)
    assert child.actual_name == "items"
    assert child.origin_field == "items"
    assert child.virtual is True


def test_frozen():
    from dataclasses import FrozenInstanceError

    v = value_from_raw("f", 1)
    with pytest.raises(FrozenInstanceError):
        v.value = 2  # type: ignore[misc]


def test_absent_value_basic():
    a = AbsentValue(actual_name="missing")
    assert a.actual_name == "missing"
