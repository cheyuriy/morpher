"""Instructions: ordered sequences of operations for a single field.

An :class:`Instruction` is the full pipeline for one (real or virtual) field.
:meth:`Instruction.build` enforces the DSL's structural rules:

* must start with an ``INPUT`` action (``take`` or ``drop``);
* a lone ``drop`` is a complete instruction;
* otherwise it must end with a ``NAMING`` or ``CASTING`` action;
* ``CASTING`` may only appear as the final action.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from morpher.dsl.operations import Operation, OperationType
from morpher.errors import InstructionError


@dataclass
class Instruction:
    """A validated sequence of operations."""

    operations: list[Operation] = field(default_factory=list)

    def add_operation(self, operation: Operation) -> None:
        self.operations.append(operation)

    @property
    def is_drop(self) -> bool:
        """True if this is a single ``drop`` instruction."""
        return (
            len(self.operations) == 1
            and self.operations[0].op_type is OperationType.INPUT
            and self.operations[0].full_op_name == "drop"
        )

    def build(self) -> Instruction:
        """Validate structure; returns self so calls can be chained."""
        ops = self.operations
        if not ops:
            raise InstructionError("Instruction must contain at least one operation")

        if ops[0].op_type is not OperationType.INPUT:
            raise InstructionError(
                f"Instruction must start with an INPUT action, got {ops[0].full_op_name!r}"
            )

        # A bare drop is complete; a bare take is not.
        if len(ops) == 1:
            if self.is_drop:
                return self
            raise InstructionError(
                "A single-action instruction must be a `drop`; "
                "`take` must be followed by further actions"
            )

        # Casting, if present, must be the terminal action only.
        for op in ops[1:-1]:
            if op.op_type is OperationType.CASTING:
                raise InstructionError("CASTING actions may only appear as the final action")

        last_type = ops[-1].op_type
        if last_type not in (OperationType.NAMING, OperationType.CASTING):
            raise InstructionError(
                "Instruction must end with a NAMING or CASTING action, "
                f"got {ops[-1].full_op_name!r}"
            )

        return self
