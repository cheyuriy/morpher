"""Post-processing phase: per-field user callables applied after rendering.

A post-processor has the signature ``fn(field_name, final_type, value) -> value``
and is applied to *every* output field; the function itself decides whether to
act based on the name and/or final type (returning the value unchanged
otherwise). This matches the spec, where post-processing is a list of callables.

Processors can be registered globally (extension point #3) or attached to a
single recipe; recipe-level processors run after global ones.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from morpher.model.final_type import FinalType
from morpher.model.schema import OutputSchema

PostProcessor = Callable[[str, FinalType, Any], Any]

_global_postprocessors: list[PostProcessor] = []


def register_postprocessor(fn: PostProcessor) -> None:
    """Register a post-processor on the process-wide list."""
    _global_postprocessors.append(fn)


def apply_postprocessors(
    output: dict[str, Any],
    schema: OutputSchema,
    extra: list[PostProcessor] | None = None,
) -> dict[str, Any]:
    """Run all global + ``extra`` processors over each output field."""
    processors = _global_postprocessors + list(extra or [])
    if not processors:
        return output

    result: dict[str, Any] = {}
    for name, value in output.items():
        final_type = schema.fields[name]
        for fn in processors:
            value = fn(name, final_type, value)
        result[name] = value
    return result
