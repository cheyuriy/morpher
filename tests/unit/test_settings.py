"""Unit tests for the Settings model and strategy aliases."""

import pytest

from morpher.errors import SettingsError
from morpher.settings import (
    AbsentInputFieldsStrategy,
    CollisionStrategy,
    OutputCollisionStrategy,
    Settings,
    SourceFieldStrategy,
)


def test_defaults():
    s = Settings()
    assert s.source_field_strategy is SourceFieldStrategy.AUTO_DROP
    assert s.absent_input_fields_strategy is AbsentInputFieldsStrategy.USE_ABSENT
    assert s.output_name_collisions_strategy is OutputCollisionStrategy.REWRITE


@pytest.mark.parametrize(
    ("alias", "expected"),
    [
        ("non_strict", AbsentInputFieldsStrategy.USE_ABSENT),
        ("strict", AbsentInputFieldsStrategy.PANIC),
        ("use_absent", AbsentInputFieldsStrategy.USE_ABSENT),
        ("PANIC", AbsentInputFieldsStrategy.PANIC),
    ],
)
def test_absent_aliases(alias, expected):
    assert AbsentInputFieldsStrategy(alias) is expected


def test_collision_aliases():
    assert CollisionStrategy("non_strict") is CollisionStrategy.REWRITE
    assert OutputCollisionStrategy("strict") is OutputCollisionStrategy.PANIC
    assert OutputCollisionStrategy("first_only") is OutputCollisionStrategy.FIRST_ONLY


def test_merge_file_config():
    s = Settings.merge({"source_field_strategy": "finalize_at_start"})
    assert s.source_field_strategy is SourceFieldStrategy.FINALIZE_AT_START


def test_overrides_win_over_file_config():
    s = Settings.merge(
        {"absent_input_fields_strategy": "use_absent"},
        {"absent_input_fields_strategy": "strict"},
    )
    assert s.absent_input_fields_strategy is AbsentInputFieldsStrategy.PANIC


def test_none_overrides_ignored():
    s = Settings.merge(
        {"absent_input_fields_strategy": "strict"},
        {"absent_input_fields_strategy": None},
    )
    assert s.absent_input_fields_strategy is AbsentInputFieldsStrategy.PANIC


def test_unknown_key_rejected():
    with pytest.raises(SettingsError):
        Settings.merge({"sorce_field_strategy": "auto_drop"})


def test_bad_value_rejected():
    with pytest.raises(SettingsError):
        Settings.merge({"source_field_strategy": "nonsense"})
