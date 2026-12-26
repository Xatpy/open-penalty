"""Full integration gate: a skipped, missing or failed test is a failure.

Tests run in up to TEST_JOBS processes (default 6, or the number of cores), the longest first. A class with setUpClass stays in one process.
The number of tests run must equal the number discovered.
They share one v2 model, built once for this run; the tests of the build itself still build their own.
"""
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


# Only affects the order: each of these rebuilds the whole model at least once.
LONGEST = ("Distribution.test_real_gate", "test_P06_P07_P08", "SchochLeaguesTests", "test_I06_combined",
           "test_complete_reconciliation", "test_rebuild_and_failure", "test_P02_P04", "test_L07", "test_K05", "test_E2_")


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def groups():
    """Independent units of work: whole classes that share a fixture, single tests otherwise."""
    out = {}
    for test in flatten(unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))):
        cls = type(test)
        shared = "setUpClass" in vars(cls) or cls.__module__ == "unittest.loader"
        out.setdefault(test.id().rsplit(".", 1)[0] if shared else test.id(), []).append(test.id())
    return out


def run(name, cache):
    start = time.monotonic()
    p = subprocess.run([sys.executable, "-m", "unittest", "-v", name], cwd=ROOT, capture_output=True, text=True,
                       env={**os.environ, "OPEN_PENALTY_MODEL_CACHE": cache})
    ran = re.search(r"^Ran (\d+) tests?", p.stderr, re.M)
    skipped = re.search(r"skipped=(\d+)", p.stderr)
    return (name, p.returncode, int(ran[1]) if ran else 0, int(skipped[1]) if skipped else 0,
            time.monotonic() - start, p.stdout + p.stderr)


def main():
    start = time.monotonic()
    work = groups()
    expected = sum(map(len, work.values()))
    order = sorted(work, key=lambda n: next((i for i, x in enumerate(LONGEST) if x in n), len(LONGEST)))
    ran = skipped = 0
    failed = []
    with (tempfile.TemporaryDirectory() as cache,
          ThreadPoolExecutor(int(os.environ.get("TEST_JOBS", min(6, os.cpu_count() or 1)))) as pool):
        for name, code, n, skip, secs, output in pool.map(lambda name: run(name, cache), order):
            ran, skipped = ran + n, skipped + skip
            ok = code == 0 and not skip and n == len(work[name])
            print(f"{'ok   ' if ok else 'FALLO'} {name} ({n}, {secs:.1f} s)", flush=True)
            if not ok:
                failed.append(name)
                print(output, flush=True)
    print(f"{ran}/{expected} tests, {skipped} omitidos, {len(failed)} grupos con fallo, {time.monotonic() - start:.0f} s")
    if failed or skipped or not ran or ran != expected:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
