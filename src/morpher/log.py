"""The package logger.

Morpher emits warnings (duplicate configuration keys, rewrite/first-only
collisions) through a standard :mod:`logging` logger rather than ``print`` or
:func:`warnings.warn`. A :class:`logging.NullHandler` is attached so that, as a
library, morpher stays silent unless the host application configures logging.
The CLI attaches its own stderr handler so command-line users see warnings.
"""

from __future__ import annotations

import logging

logger = logging.getLogger("morpher")
logger.addHandler(logging.NullHandler())
