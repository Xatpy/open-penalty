"""Full integration gate: a skipped test is a failure."""
import sys
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
suite = unittest.defaultTestLoader.discover(str(root / "tests"), top_level_dir=str(root))
result = unittest.TextTestRunner(verbosity=2).run(suite)
if result.skipped or not result.testsRun or not result.wasSuccessful():
    raise SystemExit(1)
