"""Supported file formats and extension-based detection."""

from __future__ import annotations

from enum import Enum
from pathlib import Path

from morpher.errors import IOFormatError


class FileFormat(Enum):
    """A serialization format morpher can read and write."""

    JSON = "json"
    YAML = "yaml"
    YML = "yml"
    JSONL = "jsonl"
    TOML = "toml"

    @property
    def is_list_of_records(self) -> bool:
        """True for formats that hold an array of objects (JSON Lines)."""
        return self is FileFormat.JSONL


_EXTENSION_TO_FORMAT = {
    ".json": FileFormat.JSON,
    ".yaml": FileFormat.YAML,
    ".yml": FileFormat.YML,
    ".jsonl": FileFormat.JSONL,
    ".toml": FileFormat.TOML,
}


def deduce_format(path: str | Path) -> FileFormat:
    """Infer the format from a path's extension, or raise."""
    suffix = Path(path).suffix.lower()
    fmt = _EXTENSION_TO_FORMAT.get(suffix)
    if fmt is None:
        raise IOFormatError(
            f"cannot deduce format from extension {suffix!r}; pass an explicit type"
        )
    return fmt


def resolve_format(
    explicit: str | FileFormat | None,
    path: str | Path | None = None,
    fallback: FileFormat | None = None,
) -> FileFormat:
    """Resolve a format from an explicit value, then the path, then a fallback."""
    if explicit is not None:
        if isinstance(explicit, FileFormat):
            return explicit
        try:
            return FileFormat(explicit.lower())
        except ValueError as exc:
            raise IOFormatError(f"unknown format {explicit!r}") from exc
    if path is not None:
        try:
            return deduce_format(path)
        except IOFormatError:
            if fallback is not None:
                return fallback
            raise
    if fallback is not None:
        return fallback
    raise IOFormatError("no format specified and none could be deduced")
