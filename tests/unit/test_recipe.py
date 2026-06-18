"""Unit tests for Recipe building and post-processing."""

import datetime

import pytest

from morpher.dsl.instruction import Instruction
from morpher.dsl.operations import CastOp, TakeOp
from morpher.model.final_type import FinalType
from morpher.recipe import Recipe
from morpher.settings import SourceFieldStrategy


def test_build_from_source():
    recipe = Recipe.build(source="take id . ^ integer")
    out, schema = recipe.morph({"id": "7"})
    assert out == {"id": 7}
    assert schema.fields == {"id": FinalType.INTEGER}


def test_build_from_instructions():
    instr = Instruction(operations=[TakeOp(args=("id",)), CastOp(args=("integer",))])
    recipe = Recipe.build(instructions=[instr])
    out, _ = recipe.morph({"id": "9"})
    assert out == {"id": 9}


def test_config_from_file_applied():
    recipe = Recipe.build(source="# source_field_strategy: finalize_at_finish\ntake a . ^ integer")
    assert recipe.settings.source_field_strategy is SourceFieldStrategy.FINALIZE_AT_FINISH


def test_overrides_beat_file_config():
    recipe = Recipe.build(
        source="# source_field_strategy: finalize_at_finish\ntake a . ^ integer",
        settings_overrides={"source_field_strategy": "auto_drop"},
    )
    assert recipe.settings.source_field_strategy is SourceFieldStrategy.AUTO_DROP


def test_requires_exactly_one_source():
    with pytest.raises(ValueError):
        Recipe.build()
    with pytest.raises(ValueError):
        Recipe.build(source="take a . ^ string", instructions=[])


def test_postprocessor_runs():
    def to_datetime(name, final_type, value):
        if final_type is FinalType.TIMESTAMP and value is not None:
            return datetime.datetime.fromisoformat(value)
        return value

    recipe = Recipe.build(source="take ts . ^ timestamp", postprocessors=[to_datetime])
    out, _ = recipe.morph({"ts": "2021-01-01T00:00:00+00:00"})
    assert isinstance(out["ts"], datetime.datetime)
