"""Recipe settings and the strategy enums that drive execution behaviour.

Settings come from two places: ``#name: value`` configuration lines in a
``.morph`` file, and explicit keyword arguments passed to the API. The latter
override the former (:meth:`Settings.merge`).

Each strategy enum accepts the spec's aliases (e.g. ``non_strict`` for
``rewrite``, ``strict`` for ``panic``) via a shared ``_missing_`` hook, so users
can write whichever spelling reads best in their config.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict

from morpher.errors import SettingsError


class _AliasedEnum(Enum):
    """Enum whose members can be looked up by canonical value or by alias."""

    # Dunder (not sunder) so the Enum metaclass treats it as a plain attribute
    # rather than a reserved name or a member.
    __aliases__: dict[str, str] = {}

    @classmethod
    def _missing_(cls, value: object) -> _AliasedEnum | None:
        if isinstance(value, str):
            key = value.strip().lower()
            # Match an alias, or a canonical value spelled in a different case.
            canonical = cls.__aliases__.get(key, key)
            for member in cls:
                if isinstance(member.value, str) and member.value == canonical:
                    return member
        return None


class SourceFieldStrategy(_AliasedEnum):
    """How untouched input fields are handled."""

    AUTO_DROP = "auto_drop"
    FINALIZE_AT_START = "finalize_at_start"
    FINALIZE_AT_FINISH = "finalize_at_finish"


class AbsentInputFieldsStrategy(_AliasedEnum):
    """What happens when ``take`` references a field that does not exist."""

    USE_ABSENT = "use_absent"
    PANIC = "panic"

    __aliases__ = {"non_strict": "use_absent", "strict": "panic"}


class VirtualFieldsCreationStrategy(_AliasedEnum):
    """When a NAMING action writes a virtual field."""

    DEFAULT = "default"  # only when the NAMING action is the last in the instruction
    ALWAYS_WITH_NAMING_ACTION = "always_with_naming_action"


class CollisionStrategy(_AliasedEnum):
    """How a write to virtual metadata handles an existing name."""

    REWRITE = "rewrite"
    REWRITE_WARNING = "rewrite_warning"  # like REWRITE, but logs a warning
    PANIC = "panic"

    __aliases__ = {"non_strict": "rewrite", "strict": "panic"}


class OutputCollisionStrategy(_AliasedEnum):
    """How a write to output metadata handles an existing name."""

    REWRITE = "rewrite"
    REWRITE_WARNING = "rewrite_warning"  # like REWRITE, but logs a warning
    PANIC = "panic"
    FIRST_ONLY = "first_only"
    FIRST_ONLY_WARNING = "first_only_warning"  # like FIRST_ONLY, but logs a warning

    __aliases__ = {"non_strict": "rewrite", "strict": "panic"}


class Settings(BaseModel):
    """Validated recipe configuration."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_field_strategy: SourceFieldStrategy = SourceFieldStrategy.AUTO_DROP
    absent_input_fields_strategy: AbsentInputFieldsStrategy = AbsentInputFieldsStrategy.USE_ABSENT
    virtual_fields_creation_strategy: VirtualFieldsCreationStrategy = (
        VirtualFieldsCreationStrategy.DEFAULT
    )
    virtual_name_collisions_strategy: CollisionStrategy = CollisionStrategy.REWRITE
    output_name_collisions_strategy: OutputCollisionStrategy = OutputCollisionStrategy.REWRITE

    @classmethod
    def merge(
        cls,
        file_config: dict[str, str] | None = None,
        overrides: dict[str, Any] | None = None,
    ) -> Settings:
        """Build settings from file config, then apply explicit overrides.

        ``overrides`` with ``None`` values are ignored so callers can pass a
        full kwargs dict without clobbering file config.
        """
        merged: dict[str, Any] = dict(file_config or {})
        for key, value in (overrides or {}).items():
            if value is not None:
                merged[key] = value
        try:
            return cls.model_validate(merged)
        except Exception as exc:  # pydantic ValidationError
            raise SettingsError(str(exc)) from exc
