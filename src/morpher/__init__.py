"""morpher — transform JSON-like dictionaries with a small DSL.

Public API:

* :func:`create_recipe`, :func:`create_morph`, :func:`morph` — run transforms.
* :func:`register_action`, :func:`register_apply_function`,
  :func:`register_postprocessor`, :func:`register_reader`, :func:`register_writer`
  — extension points.
* :class:`Settings`, :class:`FinalType`, :class:`OutputSchema` — supporting types.
"""

from morpher.api import create_morph, create_recipe, morph
from morpher.engine.registry import register_action, register_apply_function
from morpher.errors import MorpherError
from morpher.io import FileFormat, register_reader, register_writer
from morpher.model.final_type import FinalType
from morpher.model.schema import OutputSchema
from morpher.postprocess import register_postprocessor
from morpher.recipe import Recipe
from morpher.settings import Settings

__all__ = [
    "create_recipe",
    "create_morph",
    "morph",
    "register_action",
    "register_apply_function",
    "register_postprocessor",
    "register_reader",
    "register_writer",
    "Recipe",
    "Settings",
    "FinalType",
    "OutputSchema",
    "FileFormat",
    "MorpherError",
]
