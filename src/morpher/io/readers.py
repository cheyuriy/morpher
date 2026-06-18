"""Readers that turn files into Python data, keyed by :class:`FileFormat`.

Built-ins cover JSON, YAML, TOML and JSON Lines. JSONL yields a ``list`` of
records (an array of objects); the other formats yield a single ``dict``. Custom
formats can be registered via :func:`register_reader`, and callers may pass a
one-off reader function directly to :func:`read_file`.
"""

from __future__ import annotations

import json
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from morpher.io.formats import FileFormat

Reader = Callable[[Path], Any]


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _read_toml(path: Path) -> Any:
    with path.open("rb") as fh:
        return tomllib.load(fh)


def _read_jsonl(path: Path) -> list[Any]:
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            records.append(json.loads(line))
    return records


_readers: dict[FileFormat, Reader] = {
    FileFormat.JSON: _read_json,
    FileFormat.YAML: _read_yaml,
    FileFormat.YML: _read_yaml,
    FileFormat.TOML: _read_toml,
    FileFormat.JSONL: _read_jsonl,
}


def register_reader(fmt: FileFormat, reader: Reader) -> None:
    """Register (or override) the reader for a format (extension point #4)."""
    _readers[fmt] = reader


def read_file(
    path: str | Path,
    fmt: FileFormat,
    reader: Reader | None = None,
) -> Any:
    """Read ``path`` as ``fmt``; ``reader`` overrides the registered reader."""
    path = Path(path)
    reader = reader or _readers[fmt]
    return reader(path)
