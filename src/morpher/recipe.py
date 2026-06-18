"""The Recipe: a compiled, ready-to-run transformation.

A recipe bundles validated settings, bound instructions, the registry used to
resolve actions, and any recipe-level post-processors. It is built once (parsing
+ binding happen here) and can morph many input dictionaries.
"""

from __future__ import annotations

from typing import Any

from morpher.dsl.instruction import Instruction
from morpher.dsl.parser import Parser
from morpher.engine.binder import BoundInstruction, bind_all
from morpher.engine.executor import execute
from morpher.engine.registry import Registry, default_registry
from morpher.model.schema import OutputSchema
from morpher.postprocess import PostProcessor, apply_postprocessors
from morpher.settings import Settings


class Recipe:
    """A compiled transformation: settings + bound instructions."""

    def __init__(
        self,
        bound_instructions: list[BoundInstruction],
        settings: Settings,
        registry: Registry,
        postprocessors: list[PostProcessor] | None = None,
    ) -> None:
        self.bound_instructions = bound_instructions
        self.settings = settings
        self.registry = registry
        self.postprocessors = postprocessors or []

    @classmethod
    def build(
        cls,
        *,
        source: str | None = None,
        instructions: list[Instruction] | None = None,
        settings_overrides: dict[str, Any] | None = None,
        registry: Registry | None = None,
        postprocessors: list[PostProcessor] | None = None,
    ) -> Recipe:
        """Compile a recipe from ``.morph`` text or pre-built instructions.

        Exactly one of ``source`` or ``instructions`` must be given. File-level
        ``#config`` lines are merged with ``settings_overrides`` (the overrides
        win).
        """
        if (source is None) == (instructions is None):
            raise ValueError("provide exactly one of `source` or `instructions`")

        registry = registry or default_registry
        if source is not None:
            parser = Parser(registry.resolve_custom_operation)
            parsed, file_config = parser.parse(source)
        else:
            parsed = [instr.build() for instr in instructions or []]
            file_config = {}

        settings = Settings.merge(file_config, settings_overrides)
        bound = bind_all(parsed, registry)
        return cls(bound, settings, registry, postprocessors)

    def morph(self, data: dict[str, Any]) -> tuple[dict[str, Any], OutputSchema]:
        """Run this recipe against a single input dictionary."""
        output, schema = execute(self.bound_instructions, data, self.settings, self.registry)
        output = apply_postprocessors(output, schema, self.postprocessors)
        return output, schema
