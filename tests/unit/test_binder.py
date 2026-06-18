"""Unit tests for the operation->action binder."""

import pytest

from morpher.dsl.parser import Parser
from morpher.engine.actions import CastAction, ExtractAction, TakeAction
from morpher.engine.binder import bind_all, bind_instruction
from morpher.engine.registry import Registry
from morpher.errors import BindError
from morpher.model.final_type import FinalType


def bind_source(source: str):
    instrs, _ = Parser().parse(source)
    return bind_all(instrs, Registry())


def test_bind_simple():
    bound = bind_source('take "id" . ^ integer')
    actions = bound[0].actions
    assert isinstance(actions[0], TakeAction)
    assert actions[0].name == "id"
    assert isinstance(actions[-1], CastAction)
    assert actions[-1].final_type is FinalType.INTEGER


def test_bind_extract_compiles_jsonpath_once():
    bound = bind_source("take a . !extract $.x.y . ^ string")
    extract = bound[0].actions[1]
    assert isinstance(extract, ExtractAction)
    assert extract.raw_path.startswith("$")


def test_bind_unknown_action_raises():
    # Build an instruction referencing an op type with no registered action.
    from morpher.dsl.instruction import Instruction
    from morpher.dsl.operations import Operation, OperationType

    class GhostOp(Operation):
        op_type = OperationType.POINTER
        full_op_name = "ghost"

    instr = Instruction(operations=[GhostOp()])
    with pytest.raises(BindError):
        bind_instruction(instr, Registry())


def test_bind_cast_default_coerces_default():
    bound = bind_source("take a . ^ cast_default integer 7")
    cast = bound[0].actions[-1]
    assert cast.default_value == 7
