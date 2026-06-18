"""Output-side value and schema types.

``FinalValue`` pairs an internal :class:`~morpher.model.values.Value` with the
:class:`~morpher.model.final_type.FinalType` chosen by a casting action. It is
what lives in ``OutputMetadata`` during execution.

``OutputSchema`` is the user-facing artifact returned alongside the output
dictionary: a mapping of output field name to its final type name.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, field_serializer, field_validator

from morpher.model.final_type import FinalType
from morpher.model.values import Value


@dataclass(frozen=True)
class FinalValue:
    """An internal value tagged with the final type it was cast to."""

    value: Value
    final_type: FinalType


# The output-side metadata store: output field name -> its FinalValue.
OutputMetadata = dict[str, FinalValue]


class OutputSchema(BaseModel):
    """Maps each output field name to its :class:`FinalType`.

    This is the schema half of a morph result. In Python ``fields`` holds typed
    :class:`FinalType` members; for compatibility it can still be *constructed*
    from final-type names (e.g. ``"STRING"``) and **serializes back to those
    names**, so the on-disk/JSON form is unchanged.
    """

    model_config = ConfigDict(frozen=True)

    fields: dict[str, FinalType]

    @field_validator("fields", mode="before")
    @classmethod
    def _coerce_names(cls, value: Any) -> Any:
        """Accept final-type *names* (``"STRING"``) as well as members."""
        if isinstance(value, dict):
            return {k: (FinalType[v] if isinstance(v, str) else v) for k, v in value.items()}
        return value

    @field_serializer("fields")
    def _serialize_fields(self, fields: dict[str, FinalType]) -> dict[str, str]:
        """Serialize back to final-type names to preserve the on-disk format."""
        return {name: ft.name for name, ft in fields.items()}

    @classmethod
    def from_output_metadata(cls, output: OutputMetadata) -> OutputSchema:
        """Build a schema from an ``OutputMetadata`` mapping."""
        return cls(fields={name: fv.final_type for name, fv in output.items()})
