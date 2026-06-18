"""Data-driven integration tests.

Each subdirectory of ``cases/`` is one scenario holding:

* ``recipe.morph`` — the transformation (required)
* ``input.json`` — input data (required)
* ``expected.json`` — expected output (required unless an error is expected)
* ``expected_schema.json`` — expected OutputSchema.fields (optional)
* ``settings.json`` — strategy overrides passed to the recipe (optional)
* ``expected_error.txt`` — if present, the case must raise MorpherError, and the
  file's (stripped) contents, when non-empty, must appear in the message.

Adding a scenario is a pure-data operation: drop a folder in. A second
parametrization round-trips input/expected through the YAML reader/writer to
prove the IO layer integrates (JSON-compatible formats; TOML/JSONL have
structural limits and are covered by the IO unit tests).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from morpher.api import morph
from morpher.errors import MorpherError

CASES_DIR = Path(__file__).parent / "cases"
CASES = sorted(p for p in CASES_DIR.iterdir() if p.is_dir())


def _load(case_dir: Path):
    recipe = (case_dir / "recipe.morph").read_text()
    data = json.loads((case_dir / "input.json").read_text())
    settings = {}
    if (case_dir / "settings.json").exists():
        settings = json.loads((case_dir / "settings.json").read_text())
    return recipe, data, settings


@pytest.mark.parametrize("case_dir", CASES, ids=lambda p: p.name)
def test_case(case_dir: Path):
    recipe, data, settings = _load(case_dir)
    error_file = case_dir / "expected_error.txt"

    if error_file.exists():
        with pytest.raises(MorpherError) as exc_info:
            morph(recipe, data=data, **settings)
        expected_fragment = error_file.read_text().strip()
        if expected_fragment:
            assert expected_fragment in str(exc_info.value)
        return

    out, schema = morph(recipe, data=data, **settings)
    expected = json.loads((case_dir / "expected.json").read_text())
    assert out == expected

    schema_file = case_dir / "expected_schema.json"
    if schema_file.exists():
        # The JSON fixture stores final-type names; compare the serialized form.
        assert schema.model_dump(mode="json")["fields"] == json.loads(schema_file.read_text())


_IO_CASES = [c for c in CASES if not (c / "expected_error.txt").exists()]


@pytest.mark.parametrize("case_dir", _IO_CASES, ids=lambda p: p.name)
def test_case_via_yaml_io(case_dir: Path, tmp_path: Path):
    """Same cases, but read input from a YAML file and write output to YAML."""
    recipe, data, settings = _load(case_dir)
    in_path = tmp_path / "input.yaml"
    in_path.write_text(yaml.safe_dump(data))
    out_path = tmp_path / "output.yaml"

    out, _ = morph(
        recipe,
        input_path=str(in_path),
        output_path=str(out_path),
        **settings,
    )
    expected = json.loads((case_dir / "expected.json").read_text())
    assert out == expected
    assert yaml.safe_load(out_path.read_text()) == expected


def test_cases_discovered():
    assert CASES, "no integration cases found"
