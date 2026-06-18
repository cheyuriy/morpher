"""The internal value hierarchy.

While an instruction runs, the in-flight datum is wrapped in a :class:`Value`.
The subtype tells actions how the value may be treated (an :class:`ObjectValue`
can be flattened, a :class:`ListValue` indexed, and so on), and every value
carries the naming metadata:

* ``actual_name`` — the current name; starts from the ``take`` action and is
  rewritten by ``NAMING`` actions.
* ``origin_field`` — the real input field we started from; persists across the
  whole instruction even after renames.
* ``virtual`` — set when this value was produced as a virtual field.

Values are **immutable** (frozen dataclasses). Actions never mutate a value in
place; they return a fresh one via :func:`dataclasses.replace` or the
:meth:`Value.derive` helper. This is the deliberate fix for the mutable-state
fragility of the earlier prototype.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field, replace
from enum import Enum, auto
from typing import Any


class ScalarType(Enum):
    """The primitive JSON type backing a :class:`ScalarValue`."""

    STRING = auto()
    INTEGER = auto()
    FLOAT = auto()
    BOOLEAN = auto()
    NULL = auto()
    DATETIME = auto()
    DATE = auto()
    TIME = auto()


@dataclass(frozen=True)
class Value:
    """Base class for every internal value.

    Not instantiated directly except as a generic fallback; use the concrete
    subtypes or the :func:`value_from_raw` factory.
    """

    actual_name: str
    origin_field: str = ""
    virtual: bool = False
    value: Any = None

    def __post_init__(self) -> None:
        # Default origin_field to the current name when omitted.
        if not self.origin_field:
            object.__setattr__(self, "origin_field", self.actual_name)

    def rename(self, new_name: str) -> Value:
        """Return a copy with a new ``actual_name``."""
        return replace(self, actual_name=new_name)

    def derive(self, raw: Any) -> Value:
        """Build a new value of the right subtype from ``raw``, keeping naming.

        Used by transformation/pointer actions that dig a sub-value out of the
        current one (e.g. ``#first`` or ``!extract``) while preserving the
        ``actual_name``/``origin_field``/``virtual`` metadata.
        """
        return value_from_raw(
            self.actual_name,
            raw,
            origin_field=self.origin_field,
            virtual=self.virtual,
        )


@dataclass(frozen=True)
class ObjectValue(Value):
    """A mapping (``dict``) whose members are addressed by name."""


@dataclass(frozen=True)
class ListValue(Value):
    """A sequence (``list``) whose members are addressed by position."""


@dataclass(frozen=True)
class ScalarValue(Value):
    """A standalone value used as a whole, tagged with its :class:`ScalarType`."""

    scalar_type: ScalarType = ScalarType.NULL


@dataclass(frozen=True)
class NullValue(Value):
    """An explicit absence of value (maps to ``None`` in output)."""


@dataclass(frozen=True)
class AbsentValue(Value):
    """A value we could not identify — a missing input or unresolved virtual."""


def value_from_raw(
    name: str,
    raw: Any,
    *,
    origin_field: str = "",
    virtual: bool = False,
) -> Value:
    """Wrap a raw Python/JSON value in the matching :class:`Value` subtype.

    ``bool`` is checked **before** ``int`` because ``bool`` is a subclass of
    ``int`` in Python — the earlier prototypes got this wrong and turned
    ``True``/``False`` into integers.
    """
    common: dict[str, Any] = {
        "actual_name": name,
        "origin_field": origin_field or name,
        "virtual": virtual,
    }

    if raw is None:
        return NullValue(**common)
    if isinstance(raw, bool):
        return ScalarValue(value=raw, scalar_type=ScalarType.BOOLEAN, **common)
    if isinstance(raw, int):
        return ScalarValue(value=raw, scalar_type=ScalarType.INTEGER, **common)
    if isinstance(raw, float):
        return ScalarValue(value=raw, scalar_type=ScalarType.FLOAT, **common)
    if isinstance(raw, str):
        return ScalarValue(value=raw, scalar_type=ScalarType.STRING, **common)
    # datetime must precede date: datetime.datetime subclasses datetime.date.
    if isinstance(raw, datetime.datetime):
        return ScalarValue(value=raw, scalar_type=ScalarType.DATETIME, **common)
    if isinstance(raw, datetime.date):
        return ScalarValue(value=raw, scalar_type=ScalarType.DATE, **common)
    if isinstance(raw, datetime.time):
        return ScalarValue(value=raw, scalar_type=ScalarType.TIME, **common)
    if isinstance(raw, dict):
        return ObjectValue(value=raw, **common)
    if isinstance(raw, (list, tuple)):
        return ListValue(value=list(raw), **common)

    raise TypeError(
        f"Unsupported input type {type(raw)!r} for field {name!r}; "
        "morpher only handles JSON-compatible values."
    )


# Re-exported for callers that want the field factory used by dataclasses.
__all__ = [
    "ScalarType",
    "Value",
    "ObjectValue",
    "ListValue",
    "ScalarValue",
    "NullValue",
    "AbsentValue",
    "value_from_raw",
    "field",
]
