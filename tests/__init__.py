"""Test package bootstrap.

The library uses a ``src/`` layout, so when the package has not been
installed (e.g. running ``python3 -m unittest discover -s tests`` straight
from a checkout) ``tool_call_dedup`` is not importable. Add ``src/`` to
``sys.path`` here so the suite works whether or not the package is installed.
"""

import os
import sys

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if os.path.isdir(_SRC) and _SRC not in sys.path:
    sys.path.insert(0, _SRC)
