"""Shared structured document engine."""
from .core import Workspace, DocumentError

from .memory import Memory

__all__ = ["Workspace", "DocumentError", "Memory"]
