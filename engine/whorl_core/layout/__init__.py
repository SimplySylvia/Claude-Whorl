"""Turn the map in the store into pictures: boxes and wires in code order, each box with its column and row."""

import hashlib
from pathlib import Path

VERSION = hashlib.sha256(
    b"\0".join(file.read_bytes().replace(b"\r\n", b"\n") for file in sorted(Path(__file__).parent.glob("*.py")))
).hexdigest()[:8]
"""Changes when the code that draws does, so that no picture an older one drew is used."""
