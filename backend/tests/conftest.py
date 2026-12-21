"""Pytest configuration for backend tests."""

import sys
import os

# Ensure the backend package root is on the path when tests are run from
# inside the tests/ directory or via pytest's auto-discovery.
_backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _backend_root not in sys.path:
    sys.path.insert(0, _backend_root)
