"""Let the tests import the engine, which is run by path and never installed, and the tiny map beside this file."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
