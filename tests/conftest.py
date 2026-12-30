import sys
from pathlib import Path

# Make build_files/build.py importable as `build` for the test suite.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "build_files"))
