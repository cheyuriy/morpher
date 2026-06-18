"""Compile parsed instructions into executable actions.

Binding happens once per recipe (not per input), so argument validation and
expensive setup (JSONPath compilation, apply-function resolution) are paid a
single time. A :class:`BoundInstruction` keeps the actions alongside the source
position of its first operation for diagnostics.
"""

from __future__ import annotations

from dataclasses import dataclass

from morpher.dsl.instruction import Instruction
from morpher.dsl.operations import Operation
from morpher.engine.actions import Action
from morpher.engine.registry import Registry
from morpher.errors import BindError


@dataclass
class BoundInstruction:
    """An instruction compiled to actions, with its source instruction."""

    actions: list[Action]
    source: Instruction


def bind_operation(op: Operation, registry: Registry) -> Action:
    """Resolve and build the action for a single operation."""
    action_cls = registry.resolve_action(op.op_type, op.full_op_name)
    if action_cls is None:
        raise BindError(
            f"no action registered for {op.op_type.name.lower()} operation {op.full_op_name!r}"
        )
    try:
        return action_cls.from_operation(op, registry)
    except BindError as exc:
        pos = f" at {op.position}" if op.position is not None else ""
        raise BindError(f"{exc}{pos}") from exc


def bind_instruction(instruction: Instruction, registry: Registry) -> BoundInstruction:
    """Compile one instruction into a :class:`BoundInstruction`."""
    actions = [bind_operation(op, registry) for op in instruction.operations]
    return BoundInstruction(actions=actions, source=instruction)


def bind_all(instructions: list[Instruction], registry: Registry) -> list[BoundInstruction]:
    """Compile a list of instructions."""
    return [bind_instruction(instr, registry) for instr in instructions]
