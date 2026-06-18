"""Unit tests for the high-level API."""

import json

import pytest

import morpher
from morpher.api import create_morph, create_recipe, morph
from morpher.model.final_type import FinalType


def test_create_recipe_from_text_and_morph():
    recipe = create_recipe("take id . ^ integer")
    out, schema = recipe.morph({"id": "3"})
    assert out == {"id": 3}


def test_create_recipe_from_file(tmp_path):
    morph_file = tmp_path / "r.morph"
    morph_file.write_text("take id . ^ integer")
    recipe = create_recipe(str(morph_file))
    out, _ = recipe.morph({"id": "5"})
    assert out == {"id": 5}


def test_create_morph_with_dict():
    runner = create_morph("take id . ^ integer")
    out, _ = runner({"id": "8"})
    assert out == {"id": 8}


def test_morph_one_shot_with_data():
    out, schema = morph("take id . ^ integer", data={"id": "11"})
    assert out == {"id": 11}
    assert schema.fields == {"id": FinalType.INTEGER}


def test_morph_reads_and_writes_files(tmp_path):
    inp = tmp_path / "in.json"
    inp.write_text(json.dumps({"id": "42", "name": "X"}))
    outp = tmp_path / "out.yaml"
    out, schema = morph(
        "take id . ^ integer",
        input_path=str(inp),
        output_path=str(outp),
    )
    assert out == {"id": 42}
    assert outp.exists()
    import yaml

    assert yaml.safe_load(outp.read_text()) == {"id": 42}


def test_jsonl_list_processed_per_record(tmp_path):
    inp = tmp_path / "in.jsonl"
    inp.write_text('{"id": "1"}\n{"id": "2"}\n')
    out, schema = morph("take id . ^ integer", input_path=str(inp))
    assert out == [{"id": 1}, {"id": 2}]
    assert schema.fields == {"id": FinalType.INTEGER}


def test_non_dict_record_raises_morpher_error():
    from morpher.errors import MorpherError

    with pytest.raises(MorpherError, match="must be a dict"):
        morph("take id . ^ integer", data=[1, 2])


def test_self_referential_input_raises_morpher_error():
    from morpher.errors import MorpherError

    data: dict = {"id": "1"}
    data["self"] = data
    with pytest.raises(MorpherError, match="deeply nested or self-referential"):
        morph("take self . ^ as_is", data=data)


def test_settings_override_via_kwarg():
    out, schema = morph(
        "take a . ^ integer",
        data={"a": "1", "b": "keep"},
        source_field_strategy="finalize_at_finish",
    )
    assert out == {"a": 1, "b": "keep"}


def test_public_api_exports():
    for name in ("create_recipe", "create_morph", "morph", "register_action", "Settings"):
        assert hasattr(morpher, name)


def test_missing_input_raises():
    runner = create_morph("take a . ^ string")
    with pytest.raises(ValueError):
        runner()
