"""Output (final) types and the casting machinery.

A ``CASTING`` action attaches a :class:`FinalType` to a value and converts the
underlying datum. :meth:`FinalType.cast` performs the conversion with three
strictness modes (strict / safe / safe-with-default), mirroring the ``cast``,
``cast_safe`` and ``cast_default`` actions.

Two dispatch tables drive the behaviour:

* :data:`_CASTERS` — ``FinalType -> (value) -> (result, error)`` used at cast
  time.
* :data:`_RENDERERS` — ``FinalType -> (value) -> python`` used when the output
  dictionary is materialised. The spec notes (line 213) that, e.g., ``unixtime``
  at render time "just returns the underlying integer"; keeping render separate
  from cast lets a user override how a final type materialises without touching
  cast strictness.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from enum import Enum
from typing import Any

import arrow

CastResult = tuple[Any, Exception | None]

# Lenient DSL spellings mapped to their canonical FinalType value. Note the
# grammar's TYPE_NAME terminal also lists accepted spellings, so a new alias
# needs a grammar edit too.
_TYPE_ALIASES: dict[str, str] = {"double": "float"}


class FinalType(Enum):
    """Semantic output type usable in ``CASTING`` actions."""

    STRING = "string"
    INTEGER = "integer"
    DECIMAL = "decimal"
    FLOAT = "float"
    TIMESTAMP = "timestamp"
    UNIXTIME = "unixtime"
    UNIXTIME_MS = "unixtime_ms"
    UNIXTIME_NS = "unixtime_ns"
    BOOLEAN = "boolean"
    JSON = "json"
    DATE = "date"
    AS_IS = "as_is"

    @classmethod
    def from_name(cls, name: str) -> FinalType:
        """Resolve a DSL type keyword (e.g. ``"boolean"``) to a member.

        Lenient aliases (e.g. ``"double"`` for ``float``) are resolved via
        :data:`_TYPE_ALIASES` before the lookup.
        """
        key = name.strip().lower()
        key = _TYPE_ALIASES.get(key, key)
        try:
            return cls(key)
        except ValueError as exc:  # pragma: no cover - guarded by grammar
            raise ValueError(f"Unknown final type {name!r}") from exc

    def cast(
        self,
        value: Any,
        *,
        is_safe: bool = False,
        with_default: bool = False,
        default_value: Any = None,
    ) -> Any:
        """Convert ``value`` to this final type.

        ``None`` always passes through as ``None``. On failure the behaviour
        depends on the flags: strict (default) re-raises, ``is_safe`` returns
        ``None``, and ``is_safe + with_default`` returns ``default_value`` (or
        this type's intrinsic default).
        """
        if value is None:
            return None

        caster = _CASTERS[self]
        result, error = caster(value)
        if error is None:
            return result

        if is_safe and with_default:
            return default_value if default_value is not None else _DEFAULTS[self]
        if is_safe:
            return None
        raise error

    def render(self, value: Any) -> Any:
        """Materialise an already-cast value into a plain Python object."""
        if value is None:
            return None
        return _RENDERERS[self](value)


# --- individual casters -----------------------------------------------------


def _to_string(value: Any) -> CastResult:
    return str(value), None


def _to_integer(value: Any) -> CastResult:
    try:
        return int(value), None
    except (TypeError, ValueError) as exc:
        return None, exc


def _to_float(value: Any) -> CastResult:
    try:
        return float(value), None
    except (TypeError, ValueError) as exc:
        return None, exc


def _to_timestamp(value: Any) -> CastResult:
    try:
        if not isinstance(value, (str, int, float)):
            raise TypeError(f"cannot read timestamp from {type(value)!r}")
        return arrow.get(value).to("UTC").isoformat(), None
    except (TypeError, ValueError, arrow.parser.ParserError) as exc:
        return None, exc


def _epoch(value: Any, scale: int) -> CastResult:
    """Parse ``value`` to a UTC instant and scale the epoch seconds.

    ``scale`` is 1 for seconds, 1000 for ms, 1e9 for ns. A single parse path
    avoids the lossy double-handling of the earlier prototype.
    """
    try:
        if isinstance(value, str):
            instant = arrow.get(value)
        elif isinstance(value, (int, float)):
            instant = arrow.get(int(value))
        else:
            raise TypeError(f"cannot read unixtime from {type(value)!r}")
        return int(instant.to("UTC").timestamp() * scale), None
    except (TypeError, ValueError, arrow.parser.ParserError) as exc:
        return None, exc


def _to_bool(value: Any) -> CastResult:
    if value in (True, "true", "TRUE", "True", 1):
        return True, None
    if value in (False, "false", "FALSE", "False", 0):
        return False, None
    return None, ValueError(f"cannot read boolean from {value!r}")


def _to_json(value: Any) -> CastResult:
    try:
        return json.dumps(value, ensure_ascii=False, allow_nan=False), None
    except (TypeError, ValueError) as exc:
        return None, exc


def _to_date(value: Any) -> CastResult:
    try:
        return arrow.get(value).date().isoformat(), None
    except (TypeError, ValueError, arrow.parser.ParserError) as exc:
        return None, exc


_CASTERS: dict[FinalType, Callable[[Any], CastResult]] = {
    FinalType.STRING: _to_string,
    FinalType.INTEGER: _to_integer,
    FinalType.DECIMAL: _to_float,
    FinalType.FLOAT: _to_float,
    FinalType.TIMESTAMP: _to_timestamp,
    FinalType.UNIXTIME: lambda v: _epoch(v, 1),
    FinalType.UNIXTIME_MS: lambda v: _epoch(v, 1000),
    FinalType.UNIXTIME_NS: lambda v: _epoch(v, 1_000_000_000),
    FinalType.BOOLEAN: _to_bool,
    FinalType.JSON: _to_json,
    FinalType.DATE: _to_date,
    FinalType.AS_IS: lambda v: (v, None),
}

_DEFAULTS: dict[FinalType, Any] = {
    FinalType.STRING: "",
    FinalType.INTEGER: 0,
    FinalType.DECIMAL: 0.0,
    FinalType.FLOAT: 0.0,
    FinalType.TIMESTAMP: None,
    FinalType.UNIXTIME: 0,
    FinalType.UNIXTIME_MS: 0,
    FinalType.UNIXTIME_NS: 0,
    FinalType.BOOLEAN: None,
    FinalType.JSON: "{}",
    FinalType.DATE: None,
    FinalType.AS_IS: None,
}

# Render is the identity for every built-in final type: cast already produced
# the output-shaped value. The table exists so callers may override how a given
# type materialises (see module docstring).
_RENDERERS: dict[FinalType, Callable[[Any], Any]] = {ft: (lambda v: v) for ft in FinalType}


def register_renderer(final_type: FinalType, renderer: Callable[[Any], Any]) -> None:
    """Override how ``final_type`` materialises into Python at output time."""
    _RENDERERS[final_type] = renderer
