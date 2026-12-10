"""Make tests/fakes.py importable from every test folder (tests/, tests/review/, ...)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
