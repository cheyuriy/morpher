"""Writers that serialize Python data to files, keyed by :class:`FileFormat`.

Writers receive the output data, the destination path, and the
:class:`OutputSchema` (so custom writers can use type information). Built-ins
cover JSON, YAML, TOML and JSON Lines; register more via :func:`register_writer`.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import tomli_w
import yaml

from morpher.io.formats import FileFormat
from morpher.model.schema import OutputSchema

Writer = Callable[[Path, Any, OutputSchema], None]


def _write_json(path: Path, data: Any, schema: OutputSchema) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_yaml(path: Path, data: Any, schema: OutputSchema) -> None:
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def _write_toml(path: Path, data: Any, schema: OutputSchema) -> None:
    with path.open("wb") as fh:
        tomli_w.dump(data, fh)


def _write_jsonl(path: Path, data: Any, schema: OutputSchema) -> None:
    records = data if isinstance(data, list) else [data]
    lines = [json.dumps(record, ensure_ascii=False) for record in records]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


_writers: dict[FileFormat, Writer] = {
    FileFormat.JSON: _write_json,
    FileFormat.YAML: _write_yaml,
    FileFormat.YML: _write_yaml,
    FileFormat.TOML: _write_toml,
    FileFormat.JSONL: _write_jsonl,
}


def register_writer(fmt: FileFormat, writer: Writer) -> None:
    """Register (or override) the writer for a format (extension point #4)."""
    _writers[fmt] = writer


def write_file(
    path: str | Path,
    data: Any,
    fmt: FileFormat,
    schema: OutputSchema,
    writer: Writer | None = None,
) -> None:
    """Write ``data`` to ``path`` as ``fmt``; ``writer`` overrides the default."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = writer or _writers[fmt]
    writer(path, data, schema)
