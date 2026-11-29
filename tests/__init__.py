"""Lets one file run by name, `python3 -m unittest tests.test_chartkit`: the helpers beside the tests
(`sequence_fixture`, `test_export`) are imported by their bare names, as `discover -s tests` finds them."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
