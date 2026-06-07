"""tool-call-dedup — session-scoped exact duplicate tool-call detection.

Detect when an agent loop re-issues the exact same ``(tool_name, input)`` pair
so you can skip it, short-circuit it, or raise on it. Zero dependencies.

See :class:`CallDedup` for the main entry point.
"""

from .core import (
    CallDedup,
    CallRecord,
    DuplicateCall,
)

__version__ = "0.1.0"

__all__ = [
    "CallDedup",
    "CallRecord",
    "DuplicateCall",
    "__version__",
]
