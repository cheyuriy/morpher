"""Unit tests for FinalType casting and rendering."""

import pytest

from morpher.model.final_type import FinalType


def test_from_name_and_double_alias():
    assert FinalType.from_name("boolean") is FinalType.BOOLEAN
    assert FinalType.from_name("double") is FinalType.FLOAT
    with pytest.raises(ValueError):
        FinalType.from_name("nonesuch")


def test_none_passes_through():
    assert FinalType.INTEGER.cast(None) is None


@pytest.mark.parametrize(
    ("ft", "value", "expected"),
    [
        (FinalType.STRING, 5, "5"),
        (FinalType.INTEGER, "7", 7),
        (FinalType.FLOAT, "1.5", 1.5),
        (FinalType.DECIMAL, "2.5", 2.5),
        (FinalType.BOOLEAN, "true", True),
        (FinalType.BOOLEAN, 0, False),
        (FinalType.JSON, {"a": 1}, '{"a": 1}'),
        (FinalType.AS_IS, [1, 2], [1, 2]),
    ],
)
def test_happy_casts(ft, value, expected):
    assert ft.cast(value) == expected


def test_unixtime_scales():
    iso = "2021-01-01T00:00:00+00:00"
    sec = FinalType.UNIXTIME.cast(iso)
    assert FinalType.UNIXTIME_MS.cast(iso) == sec * 1000
    assert FinalType.UNIXTIME_NS.cast(iso) == sec * 1_000_000_000


def test_timestamp_and_date():
    assert FinalType.TIMESTAMP.cast("2021-01-01").startswith("2021-01-01T00:00:00")
    assert FinalType.DATE.cast("2021-01-01T13:00:00+00:00") == "2021-01-01"


def test_strict_failure_raises():
    with pytest.raises(ValueError):
        FinalType.INTEGER.cast("not-a-number")


def test_safe_failure_returns_none():
    assert FinalType.INTEGER.cast("nope", is_safe=True) is None


def test_default_failure_uses_type_default():
    assert FinalType.INTEGER.cast("nope", is_safe=True, with_default=True) == 0
    assert FinalType.FLOAT.cast("nope", is_safe=True, with_default=True) == 0.0
    assert FinalType.JSON.cast(object(), is_safe=True, with_default=True) == "{}"


def test_default_failure_uses_explicit_default():
    assert FinalType.INTEGER.cast("nope", is_safe=True, with_default=True, default_value=42) == 42


def test_render_identity():
    assert FinalType.UNIXTIME.render(123) == 123
    assert FinalType.STRING.render(None) is None
