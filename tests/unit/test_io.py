"""Unit tests for the IO layer."""

import pytest

from morpher.errors import IOFormatError
from morpher.io.formats import FileFormat, deduce_format, resolve_format
from morpher.io.readers import read_file, register_reader
from morpher.io.writers import write_file
from morpher.model.schema import OutputSchema

SCHEMA = OutputSchema(fields={"a": "INTEGER"})


def test_deduce_format():
    assert deduce_format("x.json") is FileFormat.JSON
    assert deduce_format("x.YAML") is FileFormat.YAML
    assert deduce_format("x.jsonl") is FileFormat.JSONL
    with pytest.raises(IOFormatError):
        deduce_format("x.txt")


def test_resolve_format_precedence():
    assert resolve_format("yaml") is FileFormat.YAML
    assert resolve_format(None, "x.toml") is FileFormat.TOML
    assert resolve_format(None, "x.txt", FileFormat.JSON) is FileFormat.JSON
    with pytest.raises(IOFormatError):
        resolve_format("bogus")


@pytest.mark.parametrize("fmt", [FileFormat.JSON, FileFormat.YAML, FileFormat.TOML])
def test_roundtrip_dict(tmp_path, fmt):
    path = tmp_path / f"data.{fmt.value}"
    data = {"a": 1, "b": "two", "c": [1, 2, 3]}
    write_file(path, data, fmt, SCHEMA)
    assert read_file(path, fmt) == data


def test_jsonl_roundtrip(tmp_path):
    path = tmp_path / "data.jsonl"
    records = [{"a": 1}, {"a": 2}]
    write_file(path, records, FileFormat.JSONL, SCHEMA)
    assert read_file(path, FileFormat.JSONL) == records


def test_custom_reader(tmp_path):
    path = tmp_path / "data.weird"
    path.write_text("ignored")
    register_reader(FileFormat.JSON, lambda p: {"custom": True})
    try:
        assert read_file(path, FileFormat.JSON, reader=lambda p: {"x": 1}) == {"x": 1}
    finally:
        # restore default reader to avoid leaking into other tests
        import json

        register_reader(FileFormat.JSON, lambda p: json.loads(p.read_text()))


def test_write_creates_parent_dirs(tmp_path):
    path = tmp_path / "nested" / "out.json"
    write_file(path, {"a": 1}, FileFormat.JSON, SCHEMA)
    assert path.exists()
