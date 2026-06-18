"""Unit tests for the DSL parser and grammar."""

import pytest

from morpher.dsl.operations import (
    AsIsOp,
    CastDefaultOp,
    CastOp,
    CastSafeOp,
    DropOp,
    ExtractOp,
    NthOp,
    Operation,
    OperationType,
    PartialOp,
    TakeOp,
)
from morpher.dsl.parser import Parser
from morpher.errors import ParseError


def parse_one(source: str):
    instructions, config = Parser().parse(source)
    return instructions, config


def test_simple_take_cast():
    instrs, config = parse_one('take "id" . ^ integer')
    assert config == {}
    assert len(instrs) == 1
    ops = instrs[0].operations
    assert isinstance(ops[0], TakeOp)
    assert ops[0].args == ("id",)
    assert isinstance(ops[-1], CastOp)
    assert ops[-1].args == ("integer",)


def test_drop_instruction():
    instrs, _ = parse_one("drop messages")
    assert isinstance(instrs[0].operations[0], DropOp)
    assert instrs[0].is_drop


def test_configuration_parsed():
    _, config = parse_one("# source_field_strategy: auto_drop\ntake id . ^ integer")
    assert config == {"source_field_strategy": "auto_drop"}


def test_duplicate_configuration_key_warns(caplog):
    import logging

    source = (
        "# source_field_strategy: auto_drop\n"
        "# source_field_strategy: finalize_at_start\n"
        "take id . ^ integer"
    )
    with caplog.at_level(logging.WARNING, logger="morpher"):
        _, config = parse_one(source)
    # Last value wins, and a warning is emitted.
    assert config == {"source_field_strategy": "finalize_at_start"}
    assert any("redefined" in r.message for r in caplog.records)


def test_comments_ignored():
    instrs, _ = parse_one("-- a comment\ntake id . ^ integer")
    assert len(instrs) == 1


def test_pointer_partial_and_nth():
    instrs, _ = parse_one("take obj . #partial[a, b] . ^ json")
    assert isinstance(instrs[0].operations[1], PartialOp)
    assert instrs[0].operations[1].args == ("a", "b")

    instrs, _ = parse_one("take items . #nth 2 . ^ string")
    nth = instrs[0].operations[1]
    assert isinstance(nth, NthOp)
    assert nth.args == ("2",)


def test_extract_jsonpath():
    instrs, _ = parse_one("take blob . !extract $.a.b . ^ string")
    extract = instrs[0].operations[1]
    assert isinstance(extract, ExtractOp)
    assert "".join(extract.args).startswith("$")


def test_default_directives():
    # Bare directives use the default action for the type.
    instrs, _ = parse_one("take x . # . ! . @ . ^ string")
    types = [op.op_type for op in instrs[0].operations]
    assert types == [
        OperationType.INPUT,
        OperationType.POINTER,
        OperationType.TRANSFORMATION,
        OperationType.NAMING,
        OperationType.CASTING,
    ]


def test_casting_keywords():
    instrs, _ = parse_one("take a . ^ cast_safe integer")
    assert isinstance(instrs[0].operations[-1], CastSafeOp)
    instrs, _ = parse_one("take a . ^ cast_default integer 0")
    last = instrs[0].operations[-1]
    assert isinstance(last, CastDefaultOp)
    assert last.args == ("integer", "0")
    instrs, _ = parse_one("take a . ^ as_is")
    assert isinstance(instrs[0].operations[-1], AsIsOp)


def test_unixtime_ms_ns_types():
    for t in ("unixtime", "unixtime_ms", "unixtime_ns"):
        instrs, _ = parse_one(f"take a . ^ {t}")
        assert instrs[0].operations[-1].args == (t,)


def test_source_position_attached():
    instrs, _ = parse_one("take id . ^ integer")
    assert instrs[0].operations[0].position is not None
    assert instrs[0].operations[0].position.line == 1


def test_unknown_operation_without_resolver_raises():
    with pytest.raises(ParseError):
        parse_one("take a . #weird . ^ string")


def test_custom_operation_resolved():
    class WeirdOp(Operation):
        op_type = OperationType.POINTER
        full_op_name = "weird"

    def resolver(op_type, name):
        if op_type is OperationType.POINTER and name == "weird":
            return WeirdOp
        return None

    instrs, _ = Parser(custom_resolver=resolver).parse("take a . #weird . ^ string")
    assert isinstance(instrs[0].operations[1], WeirdOp)


def test_parse_error_on_garbage():
    with pytest.raises(ParseError):
        parse_one("this is not valid @@@")
