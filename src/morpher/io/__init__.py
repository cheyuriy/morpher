"""File I/O: format detection and pluggable readers/writers."""

from morpher.io.formats import FileFormat, deduce_format, resolve_format
from morpher.io.readers import read_file, register_reader
from morpher.io.writers import register_writer, write_file

__all__ = [
    "FileFormat",
    "deduce_format",
    "resolve_format",
    "read_file",
    "register_reader",
    "write_file",
    "register_writer",
]
