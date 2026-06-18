"""Lark-based parser: ``.morph`` text -> instructions + configuration.

The parser is purely syntactic. It produces :class:`Instruction` objects and a
raw ``{name: value}`` configuration dict; it does not validate argument values
or know anything about execution.

Custom operations are supported through an optional ``custom_resolver`` callback
(supplied by the engine registry). When the grammar yields an
``unknown_<type>_op`` node, the parser asks the resolver for a matching
registered operation class; if none is found it raises a :class:`ParseError`.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache
from typing import Any

from lark import Lark, Tree
from lark.exceptions import LarkError

from morpher.dsl.grammar import GRAMMAR
from morpher.dsl.instruction import Instruction
from morpher.dsl.operations import (
    Operation,
    OperationType,
    rule_to_op,
    unknown_rule_to_type,
)
from morpher.dsl.position import SourcePosition
from morpher.errors import ParseError
from morpher.log import logger

CustomResolver = Callable[[OperationType, str], type[Operation] | None]


@lru_cache(maxsize=1)
def _lark() -> Lark:
    """Build (once) and cache the Lark parser."""
    return Lark(GRAMMAR, parser="earley", propagate_positions=True)


class Parser:
    """Parses morpher DSL text into instructions and configuration."""

    def __init__(self, custom_resolver: CustomResolver | None = None) -> None:
        self._custom_resolver = custom_resolver

    def parse(self, source: str) -> tuple[list[Instruction], dict[str, str]]:
        """Parse ``source`` into ``(instructions, configuration)``."""
        try:
            tree = _lark().parse(source)
        except LarkError as exc:
            raise ParseError(f"Failed to parse morph source: {exc}") from exc

        instructions: list[Instruction] = []
        configuration: dict[str, str] = {}

        for node in tree.children:
            if not isinstance(node, Tree):
                continue
            if node.data == "configuration":
                parsed_config = self._parse_configuration(node)
                for key in parsed_config:
                    if key in configuration:
                        logger.warning(
                            "configuration key %r redefined; using the latest value", key
                        )
                configuration.update(parsed_config)
            elif node.data == "instruction":
                instructions.append(self._parse_instruction(node))

        return instructions, configuration

    def _parse_configuration(self, node: Tree[Any]) -> dict[str, str]:
        name, value = node.children
        return {str(name): str(value).strip()}

    def _parse_instruction(self, node: Tree[Any]) -> Instruction:
        instruction = Instruction()
        for op_node in node.children:
            if isinstance(op_node, Tree):
                instruction.add_operation(self._parse_operation(op_node))
        try:
            return instruction.build()
        except ParseError:
            raise
        except Exception as exc:
            line = getattr(node.meta, "line", None)
            raise ParseError(f"Invalid instruction near line {line}: {exc}") from exc

    def _parse_operation(self, node: Tree[Any]) -> Operation:
        position = self._position(node)
        op_cls = rule_to_op.get(node.data)

        if op_cls is not None:
            args = tuple(str(child) for child in node.children if child is not None)
            return op_cls(args=args, position=position)

        # Unknown operation: resolve against the custom registry.
        op_type = unknown_rule_to_type.get(node.data)
        if op_type is None:
            raise ParseError(f"Unexpected grammar node {node.data!r}")

        if not node.children:
            raise ParseError(f"Malformed custom operation at {position}")

        name = str(node.children[0])
        custom_cls = self._custom_resolver(op_type, name) if self._custom_resolver else None
        if custom_cls is None:
            raise ParseError(
                f"Unknown {op_type.name.lower()} operation {name!r} at {position}; "
                "no built-in or registered custom operation matches"
            )

        args = tuple(str(child) for child in node.children[1:] if child is not None)
        return custom_cls(args=args, position=position)

    @staticmethod
    def _position(node: Tree[Any]) -> SourcePosition:
        # Lark only sets line/column when positions were propagated; otherwise
        # the attributes are absent and getattr's default already yields None,
        # so an explicit `meta.empty` guard would be redundant.
        meta = node.meta
        return SourcePosition(
            line=getattr(meta, "line", None),
            column=getattr(meta, "column", None),
        )
