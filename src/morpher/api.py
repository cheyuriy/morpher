"""High-level library API: ``create_recipe``, ``create_morph`` and ``morph``.

These mirror the three entry points in the spec:

* :func:`create_recipe` — parse/compile a recipe.
* :func:`create_morph` — return a reusable callable that morphs input data.
* :func:`morph` — a one-shot: build a recipe and run it.

Input can be a Python ``dict`` (or a ``list`` of dicts, processed per element),
or a file path with a type/reader. Output can optionally be written to a file.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from morpher.dsl.instruction import Instruction
from morpher.engine.registry import Registry
from morpher.io.formats import FileFormat, resolve_format
from morpher.io.readers import Reader, read_file
from morpher.io.writers import Writer, write_file
from morpher.model.schema import OutputSchema
from morpher.postprocess import PostProcessor
from morpher.recipe import Recipe

MorphSource = str | Path | list[Instruction]
MorphResult = tuple[Any, OutputSchema]
InputData = dict[str, Any] | list[dict[str, Any]]


def create_recipe(
    morph: MorphSource,
    *,
    postprocessors: list[PostProcessor] | None = None,
    registry: Registry | None = None,
    **settings_overrides: Any,
) -> Recipe:
    """Build a :class:`Recipe` from a ``.morph`` file path, DSL text, or instructions."""
    if isinstance(morph, list):
        return Recipe.build(
            instructions=morph,
            settings_overrides=settings_overrides,
            registry=registry,
            postprocessors=postprocessors,
        )
    source = _load_morph_source(morph)
    return Recipe.build(
        source=source,
        settings_overrides=settings_overrides,
        registry=registry,
        postprocessors=postprocessors,
    )


def create_morph(
    morph: MorphSource,
    *,
    postprocessors: list[PostProcessor] | None = None,
    registry: Registry | None = None,
    **settings_overrides: Any,
) -> Callable[..., MorphResult]:
    """Return a callable that morphs input data using a freshly built recipe."""
    recipe = create_recipe(
        morph,
        postprocessors=postprocessors,
        registry=registry,
        **settings_overrides,
    )

    def run(
        data: InputData | None = None,
        *,
        input_path: str | Path | None = None,
        input_type: str | FileFormat | None = None,
        input_reader: Reader | None = None,
        output_path: str | Path | None = None,
        output_type: str | FileFormat | None = None,
        output_writer: Writer | None = None,
    ) -> MorphResult:
        resolved = _read_input(data, input_path, input_type, input_reader)
        output, schema = _apply_recipe(recipe, resolved)
        if output_path is not None:
            fmt = resolve_format(output_type, output_path, _input_fmt(input_path, input_type))
            write_file(output_path, output, fmt, schema, output_writer)
        return output, schema

    return run


def morph(
    morph: MorphSource,
    *,
    data: InputData | None = None,
    input_path: str | Path | None = None,
    input_type: str | FileFormat | None = None,
    input_reader: Reader | None = None,
    output_path: str | Path | None = None,
    output_type: str | FileFormat | None = None,
    output_writer: Writer | None = None,
    postprocessors: list[PostProcessor] | None = None,
    registry: Registry | None = None,
    **settings_overrides: Any,
) -> MorphResult:
    """One-shot: build a recipe and run it against the given input."""
    runner = create_morph(
        morph,
        postprocessors=postprocessors,
        registry=registry,
        **settings_overrides,
    )
    return runner(
        data,
        input_path=input_path,
        input_type=input_type,
        input_reader=input_reader,
        output_path=output_path,
        output_type=output_type,
        output_writer=output_writer,
    )


# --- helpers ----------------------------------------------------------------


def _load_morph_source(morph: str | Path) -> str:
    """Return DSL text from a path (if it points to a file) or as-is."""
    if isinstance(morph, Path):
        return morph.read_text(encoding="utf-8")
    # A short string that names an existing file is read; otherwise it is DSL.
    try:
        if Path(morph).is_file():
            return Path(morph).read_text(encoding="utf-8")
    except OSError:
        pass
    return morph


def _read_input(
    data: InputData | None,
    input_path: str | Path | None,
    input_type: str | FileFormat | None,
    input_reader: Reader | None,
) -> InputData:
    if data is not None:
        return data
    if input_path is None:
        raise ValueError("provide either `data` or `input_path`")
    fmt = resolve_format(input_type, input_path)
    result: InputData = read_file(input_path, fmt, input_reader)
    return result


def _input_fmt(
    input_path: str | Path | None, input_type: str | FileFormat | None
) -> FileFormat | None:
    if input_type is not None:
        return resolve_format(input_type)
    if input_path is not None:
        try:
            return resolve_format(None, input_path)
        except Exception:
            return None
    return None


def _apply_recipe(recipe: Recipe, data: InputData) -> MorphResult:
    """Run the recipe; a list input is processed record-by-record."""
    if isinstance(data, list):
        outputs = []
        schema = OutputSchema(fields={})
        for record in data:
            out, schema = recipe.morph(record)
            outputs.append(out)
        return outputs, schema
    return recipe.morph(data)
