"""DSL front-end: grammar, parser, operations, and instructions.

This package turns ``.morph`` text into a validated list of
:class:`~morpher.dsl.instruction.Instruction` objects plus a raw configuration
dict. It has no knowledge of how instructions execute.
"""

from morpher.dsl.instruction import Instruction
from morpher.dsl.operations import (
    Operation,
    OperationType,
    op_type_to_directive,
)
from morpher.dsl.parser import Parser

__all__ = [
    "Instruction",
    "Operation",
    "OperationType",
    "op_type_to_directive",
    "Parser",
]
