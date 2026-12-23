"""What one file says, on its own: its functions, calls, loops, imports and exports. Nothing here looks at another file."""

from .extract import VERSION, extract

__all__ = ["VERSION", "extract"]
