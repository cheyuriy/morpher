"""The morph execution loop.

Runs bound instructions against an input dictionary, honouring every configured
strategy, and produces the output dictionary plus its :class:`OutputSchema`.

Design notes:

* ``Value`` objects are immutable; this module is the single owner that mutates
  the metadata stores on :class:`MorphState`.
* NAMING actions only rename the in-flight value; *this* module decides whether
  to persist a virtual field (gated by position + ``virtual_fields_creation_strategy``)
  and how to resolve name collisions.
* CASTING actions only produce the cast value + final type; *this* module decides
  whether to persist output (skipping ``Absent``) and resolves output collisions.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from morpher.dsl.instruction import Instruction
from morpher.dsl.operations import TakeOp
from morpher.dsl.position import SourcePosition
from morpher.engine.actions import (
    Action,
    AsIsAction,
    DropAction,
    NamingAction,
    TakeAction,
)
from morpher.engine.binder import BoundInstruction, bind_all
from morpher.engine.registry import Registry
from morpher.engine.state import MorphState, VirtualMetadata
from morpher.errors import ExecutionError, MorpherError
from morpher.log import logger
from morpher.model.final_type import FinalType
from morpher.model.schema import FinalValue, OutputMetadata, OutputSchema
from morpher.model.values import AbsentValue, ListValue, NullValue, ObjectValue, Value
from morpher.settings import (
    AbsentInputFieldsStrategy,
    CollisionStrategy,
    OutputCollisionStrategy,
    Settings,
    SourceFieldStrategy,
    VirtualFieldsCreationStrategy,
)


def execute(
    bound_instructions: list[BoundInstruction],
    data: dict[str, Any],
    settings: Settings,
    registry: Registry,
) -> tuple[dict[str, Any], OutputSchema]:
    """Run a recipe against ``data`` and return ``(output, schema)``."""
    state = MorphState.from_input(data)

    pre, post = _source_field_instructions(bound_instructions, state, settings, registry)

    for instr in pre:
        _run_instruction(instr, state, settings, track_cursor=False, finalization=True)
    for index, instr in enumerate(bound_instructions):
        state.cursor.instruction_index = index
        _run_instruction(instr, state, settings, track_cursor=True)
    for instr in post:
        _run_instruction(instr, state, settings, track_cursor=False, finalization=True)

    try:
        output = _render(state.output_metadata)
    except RecursionError as exc:
        raise ExecutionError("input data is too deeply nested or self-referential") from exc
    schema = OutputSchema.from_output_metadata(state.output_metadata)
    return output, schema


def _source_field_instructions(
    bound_instructions: list[BoundInstruction],
    state: MorphState,
    settings: Settings,
    registry: Registry,
) -> tuple[list[BoundInstruction], list[BoundInstruction]]:
    """Synthesize ``take <f> . ^ as_is`` instructions per source_field_strategy.

    Returns ``(pre, post)`` lists to run before/after the user instructions.
    Fields explicitly dropped by the user are skipped so ``drop`` wins over
    auto-finalization regardless of ordering.
    """
    strategy = settings.source_field_strategy
    if strategy is SourceFieldStrategy.AUTO_DROP:
        return [], []

    dropped = _user_dropped_names(bound_instructions)
    synthesized = [
        _as_is_instruction(name, registry) for name in state.input_metadata if name not in dropped
    ]
    if strategy is SourceFieldStrategy.FINALIZE_AT_START:
        return synthesized, []
    return [], synthesized  # FINALIZE_AT_FINISH


def _user_dropped_names(bound_instructions: list[BoundInstruction]) -> set[str]:
    names: set[str] = set()
    for instr in bound_instructions:
        head = instr.actions[0]
        if isinstance(head, DropAction):
            names.add(head.name)
    return names


def _as_is_instruction(name: str, registry: Registry) -> BoundInstruction:
    instr = Instruction(operations=[TakeOp(args=(name,))])
    bound = bind_all([instr], registry)[0]
    # Append an as_is casting action so the field is finalized unchanged.
    bound.actions.append(AsIsAction())
    return bound


def _run_instruction(
    instr: BoundInstruction,
    state: MorphState,
    settings: Settings,
    *,
    track_cursor: bool,
    finalization: bool = False,
) -> None:
    actions = instr.actions
    head = actions[0]

    if track_cursor:
        state.cursor.action_index = 0
        state.cursor.action_name = head.op_name
        state.cursor.position = _position(instr, 0)

    if isinstance(head, DropAction):
        if head.name in state.input_metadata:
            state.dropped_fields.append(head.name)
        return  # dropping a virtual field is a no-op

    if not isinstance(head, TakeAction):  # pragma: no cover - guarded by grammar
        raise ExecutionError("instruction must start with take or drop", state.cursor)

    value = _resolve_take(head.name, state, settings.absent_input_fields_strategy)

    last_index = len(actions) - 1
    for i in range(1, len(actions)):
        action = actions[i]
        if track_cursor:
            state.cursor.action_index = i
            state.cursor.action_name = action.op_name
            state.cursor.position = _position(instr, i)

        value = _run_action(action, value, state)

        if isinstance(action, NamingAction):
            create = i == last_index or (
                settings.virtual_fields_creation_strategy
                is VirtualFieldsCreationStrategy.ALWAYS_WITH_NAMING_ACTION
            )
            if create:
                _write_virtual(
                    action.virtual_entries(value),
                    state,
                    settings.virtual_name_collisions_strategy,
                )

        if action.is_casting:
            _write_output(
                value,
                action.final_type,  # type: ignore[attr-defined]
                state,
                settings,
                finalization=finalization,
            )


def _run_action(action: Action, value: Value, state: MorphState) -> Value:
    try:
        return action.run(value, state)
    except MorpherError as exc:
        if isinstance(exc, ExecutionError) and exc.cursor is None:
            raise ExecutionError(str(exc), state.cursor) from exc
        raise
    except Exception as exc:
        raise ExecutionError(str(exc), state.cursor) from exc


def _resolve_take(name: str, state: MorphState, strategy: AbsentInputFieldsStrategy) -> Value:
    if name in state.virtual_metadata:
        return state.virtual_metadata[name].rename(name)
    if name in state.input_metadata:
        return state.input_metadata[name]
    # Allow taking a split/flattened virtual field by its base name ($N omitted).
    for key, value in state.virtual_metadata.items():
        if key.split("$", 1)[0] == name:
            return value.rename(name)

    if strategy is AbsentInputFieldsStrategy.PANIC:
        raise ExecutionError(f"input field {name!r} is absent", state.cursor)
    return AbsentValue(actual_name=name)


def _write_virtual(
    entries: VirtualMetadata, state: MorphState, strategy: CollisionStrategy
) -> None:
    for name, value in entries.items():
        if name in state.virtual_metadata:
            if strategy is CollisionStrategy.PANIC:
                raise ExecutionError(f"virtual field {name!r} already exists", state.cursor)
            if strategy is CollisionStrategy.REWRITE_WARNING:
                logger.warning("virtual field %r rewritten (at %s)", name, state.cursor)
        # Mark the stored field as virtual and ensure its name matches the key.
        state.virtual_metadata[name] = replace(value, actual_name=name, virtual=True)


def _write_output(
    value: Value,
    final_type: FinalType,
    state: MorphState,
    settings: Settings,
    *,
    finalization: bool = False,
) -> None:
    if isinstance(value, AbsentValue):
        return  # absent values are not written to output

    name = value.actual_name
    # Auto-finalization of source fields must never clobber a field the user
    # explicitly produced, so it behaves as first-only regardless of setting.
    strategy = (
        OutputCollisionStrategy.FIRST_ONLY
        if finalization
        else settings.output_name_collisions_strategy
    )
    if name in state.output_metadata:
        if strategy is OutputCollisionStrategy.PANIC:
            raise ExecutionError(f"output field {name!r} already exists", state.cursor)
        if strategy is OutputCollisionStrategy.FIRST_ONLY:
            return
        if strategy is OutputCollisionStrategy.FIRST_ONLY_WARNING:
            logger.warning("output field %r kept (first-only) (at %s)", name, state.cursor)
            return
        if strategy is OutputCollisionStrategy.REWRITE_WARNING:
            logger.warning("output field %r rewritten (at %s)", name, state.cursor)
    state.output_metadata[name] = FinalValue(value=value, final_type=final_type)


def _position(instr: BoundInstruction, index: int) -> SourcePosition | None:
    ops = instr.source.operations
    if 0 <= index < len(ops):
        return ops[index].position
    return None


# --- output rendering -------------------------------------------------------


def _render(output_metadata: OutputMetadata) -> dict[str, Any]:
    return {name: _value_to_python(fv.value, fv.final_type) for name, fv in output_metadata.items()}


def _value_to_python(value: Value, final_type: FinalType) -> Any:
    if isinstance(value, (NullValue, AbsentValue)):
        return None
    if isinstance(value, ObjectValue):
        return {k: _raw_to_python(v, final_type) for k, v in value.value.items()}
    if isinstance(value, ListValue):
        return [_raw_to_python(v, final_type) for v in value.value]
    return final_type.render(value.value)


def _raw_to_python(raw: Any, final_type: FinalType) -> Any:
    """Recursively unwrap nested Value objects / containers into plain Python."""
    if isinstance(raw, Value):
        return _value_to_python(raw, final_type)
    if isinstance(raw, dict):
        return {k: _raw_to_python(v, final_type) for k, v in raw.items()}
    if isinstance(raw, list):
        return [_raw_to_python(v, final_type) for v in raw]
    return final_type.render(raw)
