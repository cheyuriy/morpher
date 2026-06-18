"""Command-line interface for morpher (built with Typer)."""

from __future__ import annotations

import glob
import logging
import sys
from pathlib import Path

import typer

from morpher.api import create_morph
from morpher.errors import MorpherError
from morpher.io.formats import FileFormat, resolve_format
from morpher.log import logger


def _enable_stderr_warnings() -> None:
    """Surface morpher warnings on stderr for CLI users (idempotent)."""
    if any(isinstance(h, logging.StreamHandler) for h in logger.handlers):
        return
    handler = logging.StreamHandler(sys.stderr)
    handler.setLevel(logging.WARNING)
    handler.setFormatter(logging.Formatter("Warning: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.WARNING)


app = typer.Typer(
    add_completion=False,
    help="Transform JSON-like files using a .morph recipe.",
    no_args_is_help=True,
)


@app.command()
def run(
    input: str = typer.Option(  # noqa: A002 - matches the documented flag name
        ..., "--input", "-i", help="Input file or glob pattern."
    ),
    morph: Path = typer.Option(..., "--morph", "-m", help="Path to the .morph recipe."),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Output file (single input only)."
    ),
    output_dir: Path | None = typer.Option(
        None, "--output-dir", help="Output directory (multiple inputs)."
    ),
    input_type: str | None = typer.Option(
        None, "--input-type", help="json|yaml|yml|jsonl|toml (else deduced)."
    ),
    output_type: str | None = typer.Option(
        None, "--output-type", help="Output format (else same as input)."
    ),
    inplace: bool = typer.Option(False, "--inplace", help="Overwrite input files."),
    set_extensions: bool = typer.Option(
        False, "--set-extensions", help="Swap extension when types differ."
    ),
) -> None:
    """Run a morph recipe over one or more input files."""
    _enable_stderr_warnings()
    inputs = [Path(p) for p in sorted(glob.glob(input))]
    if not inputs:
        typer.echo(f"No input files match {input!r}", err=True)
        raise typer.Exit(code=1)

    multiple = len(inputs) > 1
    _validate_destination(multiple, inplace, output, output_dir)

    try:
        runner = create_morph(morph)
        for src in inputs:
            in_fmt = resolve_format(input_type, src)
            data = None
            out_path = _output_path(
                src, multiple, inplace, output, output_dir, in_fmt, output_type, set_extensions
            )
            out_fmt = resolve_format(output_type, out_path, in_fmt)
            runner(
                data,
                input_path=src,
                input_type=in_fmt,
                output_path=out_path,
                output_type=out_fmt,
            )
            typer.echo(f"{src} -> {out_path}")
    except MorpherError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc


def _validate_destination(
    multiple: bool, inplace: bool, output: Path | None, output_dir: Path | None
) -> None:
    if inplace:
        return
    if multiple and output_dir is None:
        raise typer.BadParameter("--output-dir is required for multiple inputs")
    if not multiple and output is None:
        raise typer.BadParameter("--output is required for a single input")


def _output_path(
    src: Path,
    multiple: bool,
    inplace: bool,
    output: Path | None,
    output_dir: Path | None,
    in_fmt: FileFormat,
    output_type: str | None,
    set_extensions: bool,
) -> Path:
    if inplace:
        dest = src
    elif multiple:
        assert output_dir is not None
        dest = output_dir / src.name
    else:
        assert output is not None
        return output  # explicit single-file output is used verbatim

    # set-extensions: swap the extension when input/output formats differ.
    if set_extensions and output_type is not None:
        out_fmt = resolve_format(output_type)
        if out_fmt is not in_fmt:
            dest = dest.with_suffix(f".{out_fmt.value}")
    return dest


def main() -> None:  # pragma: no cover - thin wrapper for console_scripts
    app()


if __name__ == "__main__":  # pragma: no cover
    main()
