"""Executable actions — the runtime behaviour behind each operation.

The action classes are organised by operation category into submodules
(``input``, ``pointer``, ``transformation``, ``naming``, ``casting``) on top of
the shared bases in ``base``. They are re-exported here so callers keep importing
straight from ``morpher.engine.actions``.

The logic is harvested from the earlier working prototype but reworked to never
mutate a value in place.
"""

from __future__ import annotations

from morpher.engine.actions.base import (
    Action,
    CastingAction,
    InputAction,
    NamingAction,
    PassthroughTransformationAction,
    PointerAction,
    TransformationAction,
    _PassthroughAction,
)
from morpher.engine.actions.casting import (
    AsIsAction,
    CastAction,
    CastDefaultAction,
    CastSafeAction,
)
from morpher.engine.actions.input import DropAction, TakeAction
from morpher.engine.actions.naming import (
    AliasAction,
    PrefixAction,
    SplitAction,
    SuffixAction,
)
from morpher.engine.actions.pointer import (
    FirstAction,
    FullAction,
    LastAction,
    NthAction,
    PartialAction,
)
from morpher.engine.actions.transformation import (
    ApplyAction,
    ExtractAction,
    FlattenAction,
    IdAction,
    LowerAction,
    UpperAction,
)

# All built-in action classes, for registry seeding.
BUILTIN_ACTIONS: tuple[type[Action], ...] = (
    TakeAction,
    DropAction,
    FullAction,
    PartialAction,
    FirstAction,
    LastAction,
    NthAction,
    IdAction,
    ExtractAction,
    FlattenAction,
    ApplyAction,
    LowerAction,
    UpperAction,
    AliasAction,
    PrefixAction,
    SuffixAction,
    SplitAction,
    CastAction,
    CastSafeAction,
    CastDefaultAction,
    AsIsAction,
)

__all__ = [
    "BUILTIN_ACTIONS",
    "Action",
    "InputAction",
    "PointerAction",
    "TransformationAction",
    "PassthroughTransformationAction",
    "NamingAction",
    "CastingAction",
    "_PassthroughAction",
    "TakeAction",
    "DropAction",
    "FullAction",
    "PartialAction",
    "FirstAction",
    "LastAction",
    "NthAction",
    "IdAction",
    "ExtractAction",
    "FlattenAction",
    "ApplyAction",
    "LowerAction",
    "UpperAction",
    "AliasAction",
    "PrefixAction",
    "SuffixAction",
    "SplitAction",
    "CastAction",
    "CastSafeAction",
    "CastDefaultAction",
    "AsIsAction",
]
