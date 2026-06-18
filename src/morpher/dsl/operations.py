"""Syntactic operation records produced by the parser.

An :class:`Operation` is the parsed form of one DSL action: its type, keyword
name, raw string arguments, and (optionally) a source position pointing back
into the ``.morph`` file. It is intentionally *syntactic* — argument validation
and any conversion to executable behaviour happen later, in the engine's binder.

Each concrete subclass corresponds to a grammar rule alias; :data:`rule_to_op`
maps those aliases to classes so the parser can instantiate them. Custom
operations are ordinary subclasses registered separately (see
``morpher.engine.registry``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import ClassVar

from morpher.dsl.position import SourcePosition

__all__ = ["SourcePosition"]  # re-exported for backwards compatibility


class OperationType(Enum):
    """The five action categories of the DSL, plus an unknown fallback."""

    INPUT = auto()
    POINTER = auto()
    TRANSFORMATION = auto()
    NAMING = auto()
    CASTING = auto()
    UNKNOWN = auto()


op_type_to_directive: dict[OperationType, str] = {
    OperationType.INPUT: "",
    OperationType.POINTER: "#",
    OperationType.TRANSFORMATION: "!",
    OperationType.NAMING: "@",
    OperationType.CASTING: "^",
}


@dataclass(frozen=True)
class Operation:
    """Base class for a parsed operation.

    Subclasses set the three class variables; instances hold the parsed
    ``args`` and an optional ``position``.
    """

    op_type: ClassVar[OperationType] = OperationType.UNKNOWN
    full_op_name: ClassVar[str] = "unknown"

    args: tuple[str, ...] = ()
    position: SourcePosition | None = field(default=None, compare=False)

    @property
    def directive(self) -> str:
        return op_type_to_directive[self.op_type]


# --- INPUT ------------------------------------------------------------------


class TakeOp(Operation):
    op_type = OperationType.INPUT
    full_op_name = "take"


class DropOp(Operation):
    op_type = OperationType.INPUT
    full_op_name = "drop"


# --- POINTER ----------------------------------------------------------------


class FullOp(Operation):
    op_type = OperationType.POINTER
    full_op_name = "full"


class PartialOp(Operation):
    op_type = OperationType.POINTER
    full_op_name = "partial"


class FirstOp(Operation):
    op_type = OperationType.POINTER
    full_op_name = "first"


class LastOp(Operation):
    op_type = OperationType.POINTER
    full_op_name = "last"


class NthOp(Operation):
    op_type = OperationType.POINTER
    full_op_name = "nth"


# --- TRANSFORMATION ---------------------------------------------------------


class IdOp(Operation):
    op_type = OperationType.TRANSFORMATION
    full_op_name = "id"


class ExtractOp(Operation):
    op_type = OperationType.TRANSFORMATION
    full_op_name = "extract"


class FlattenOp(Operation):
    op_type = OperationType.TRANSFORMATION
    full_op_name = "flatten"


class ApplyOp(Operation):
    op_type = OperationType.TRANSFORMATION
    full_op_name = "apply"


class LowerOp(Operation):
    op_type = OperationType.TRANSFORMATION
    full_op_name = "lower"


class UpperOp(Operation):
    op_type = OperationType.TRANSFORMATION
    full_op_name = "upper"


# --- NAMING -----------------------------------------------------------------


class AliasOp(Operation):
    op_type = OperationType.NAMING
    full_op_name = "alias"


class PrefixOp(Operation):
    op_type = OperationType.NAMING
    full_op_name = "prefix"


class SuffixOp(Operation):
    op_type = OperationType.NAMING
    full_op_name = "suffix"


class SplitOp(Operation):
    op_type = OperationType.NAMING
    full_op_name = "split"


# --- CASTING ----------------------------------------------------------------


class CastOp(Operation):
    op_type = OperationType.CASTING
    full_op_name = "cast"


class CastSafeOp(Operation):
    op_type = OperationType.CASTING
    full_op_name = "cast_safe"


class CastDefaultOp(Operation):
    op_type = OperationType.CASTING
    full_op_name = "cast_default"


class AsIsOp(Operation):
    op_type = OperationType.CASTING
    full_op_name = "as_is"


# Every built-in operation class. The grammar rule alias for each is simply
# ``<full_op_name>_op``, so :data:`rule_to_op` is derived rather than hand-listed
# (one less place to update when adding an op).
_OP_CLASSES: tuple[type[Operation], ...] = (
    TakeOp,
    DropOp,
    FullOp,
    PartialOp,
    FirstOp,
    LastOp,
    NthOp,
    IdOp,
    ExtractOp,
    FlattenOp,
    ApplyOp,
    LowerOp,
    UpperOp,
    AliasOp,
    PrefixOp,
    SuffixOp,
    SplitOp,
    CastOp,
    CastSafeOp,
    CastDefaultOp,
    AsIsOp,
)

# Maps grammar rule aliases to operation classes.
rule_to_op: dict[str, type[Operation]] = {
    f"{op_cls.full_op_name}_op": op_cls for op_cls in _OP_CLASSES
}

# Maps the grammar's unknown_<type>_op rule alias to the operation type whose
# custom registry should be consulted.
unknown_rule_to_type: dict[str, OperationType] = {
    "unknown_input_op": OperationType.INPUT,
    "unknown_pointer_op": OperationType.POINTER,
    "unknown_transformation_op": OperationType.TRANSFORMATION,
    "unknown_naming_op": OperationType.NAMING,
    "unknown_casting_op": OperationType.CASTING,
}
