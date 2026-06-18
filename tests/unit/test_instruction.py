"""Unit tests for instruction structural validation."""

import pytest

from morpher.dsl.instruction import Instruction
from morpher.dsl.operations import (
    AliasOp,
    CastOp,
    DropOp,
    FirstOp,
    TakeOp,
)
from morpher.errors import InstructionError


def build(*ops):
    instr = Instruction()
    for op in ops:
        instr.add_operation(op)
    return instr.build()


def test_empty_instruction_rejected():
    with pytest.raises(InstructionError):
        build()


def test_must_start_with_input():
    with pytest.raises(InstructionError):
        build(FirstOp(), CastOp(args=("string",)))


def test_bare_drop_is_valid():
    instr = build(DropOp(args=("x",)))
    assert instr.is_drop


def test_bare_take_is_invalid():
    with pytest.raises(InstructionError):
        build(TakeOp(args=("x",)))


def test_must_end_with_naming_or_casting():
    with pytest.raises(InstructionError):
        build(TakeOp(args=("x",)), FirstOp())


def test_ends_with_casting_ok():
    build(TakeOp(args=("x",)), FirstOp(), CastOp(args=("string",)))


def test_ends_with_naming_ok():
    build(TakeOp(args=("x",)), AliasOp(args=("y",)))


def test_casting_only_at_end():
    with pytest.raises(InstructionError):
        build(TakeOp(args=("x",)), CastOp(args=("string",)), AliasOp(args=("y",)))
