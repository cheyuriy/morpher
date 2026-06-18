"""Unit tests for FinalValue and OutputSchema."""

from morpher.model.final_type import FinalType
from morpher.model.schema import FinalValue, OutputSchema
from morpher.model.values import value_from_raw


def test_output_schema_from_metadata():
    output = {
        "a": FinalValue(value_from_raw("a", 1), FinalType.INTEGER),
        "b": FinalValue(value_from_raw("b", "x"), FinalType.STRING),
    }
    schema = OutputSchema.from_output_metadata(output)
    # Python access yields typed FinalType members.
    assert schema.fields == {"a": FinalType.INTEGER, "b": FinalType.STRING}


def test_output_schema_serializable():
    # Constructible from final-type names; serializes back to those names.
    schema = OutputSchema(fields={"a": "INTEGER"})
    assert schema.fields == {"a": FinalType.INTEGER}
    assert schema.model_dump() == {"fields": {"a": "INTEGER"}}
    assert schema.model_dump(mode="json") == {"fields": {"a": "INTEGER"}}
