"""Unit tests for the Typer CLI."""

import json

import yaml
from typer.testing import CliRunner

from morpher.cli import app

runner = CliRunner()


def write_morph(tmp_path):
    m = tmp_path / "r.morph"
    m.write_text("take id . ^ integer\ntake name . ^ string")
    return m


def test_single_file(tmp_path):
    morph = write_morph(tmp_path)
    inp = tmp_path / "in.json"
    inp.write_text(json.dumps({"id": "1", "name": "a"}))
    outp = tmp_path / "out.json"
    result = runner.invoke(app, ["--input", str(inp), "--morph", str(morph), "--output", str(outp)])
    assert result.exit_code == 0, result.output
    assert json.loads(outp.read_text()) == {"id": 1, "name": "a"}


def test_single_missing_output_errors(tmp_path):
    morph = write_morph(tmp_path)
    inp = tmp_path / "in.json"
    inp.write_text("{}")
    result = runner.invoke(app, ["--input", str(inp), "--morph", str(morph)])
    assert result.exit_code != 0


def test_multiple_files_to_output_dir(tmp_path):
    morph = write_morph(tmp_path)
    (tmp_path / "a.json").write_text(json.dumps({"id": "1", "name": "a"}))
    (tmp_path / "b.json").write_text(json.dumps({"id": "2", "name": "b"}))
    out_dir = tmp_path / "out"
    result = runner.invoke(
        app,
        [
            "--input",
            str(tmp_path / "*.json"),
            "--morph",
            str(morph),
            "--output-dir",
            str(out_dir),
        ],
    )
    assert result.exit_code == 0, result.output
    assert json.loads((out_dir / "a.json").read_text())["id"] == 1
    assert json.loads((out_dir / "b.json").read_text())["id"] == 2


def test_set_extensions_changes_suffix(tmp_path):
    morph = write_morph(tmp_path)
    (tmp_path / "a.json").write_text(json.dumps({"id": "1", "name": "a"}))
    (tmp_path / "b.json").write_text(json.dumps({"id": "2", "name": "b"}))
    out_dir = tmp_path / "out"
    result = runner.invoke(
        app,
        [
            "--input",
            str(tmp_path / "*.json"),
            "--morph",
            str(morph),
            "--output-dir",
            str(out_dir),
            "--output-type",
            "yaml",
            "--set-extensions",
        ],
    )
    assert result.exit_code == 0, result.output
    assert (out_dir / "a.yaml").exists()
    assert yaml.safe_load((out_dir / "a.yaml").read_text())["id"] == 1


def test_inplace(tmp_path):
    morph = write_morph(tmp_path)
    inp = tmp_path / "in.json"
    inp.write_text(json.dumps({"id": "7", "name": "z"}))
    result = runner.invoke(app, ["--input", str(inp), "--morph", str(morph), "--inplace"])
    assert result.exit_code == 0, result.output
    assert json.loads(inp.read_text()) == {"id": 7, "name": "z"}


def test_no_match_errors(tmp_path):
    morph = write_morph(tmp_path)
    result = runner.invoke(
        app, ["--input", str(tmp_path / "nope*.json"), "--morph", str(morph), "--inplace"]
    )
    assert result.exit_code != 0
