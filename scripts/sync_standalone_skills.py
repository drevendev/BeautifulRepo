"""Regenerate or check every standalone skill bundle in this BeautifulRepo checkout."""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
GENERATORS = (
    "sync_standalone_audit.py",
    "sync_standalone_readme.py",
    "sync_standalone_release.py",
    "sync_standalone_trust.py",
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Regenerate copies; default is read-only")
    args = parser.parse_args(argv)
    failed = []
    for name in GENERATORS:
        command = [sys.executable, "-I", str(ROOT / "scripts" / name)]
        if args.write:
            command.append("--write")
        print(f"== {name} ==", flush=True)
        try:
            status = subprocess.run(command, cwd=ROOT, check=False).returncode
        except OSError as exc:
            print(f"ERROR: {name}: {exc}", file=sys.stderr)
            status = 2
        if status:
            failed.append(f"{name} (exit {status})")
    if failed:
        print(f"FAIL: {', '.join(failed)}", file=sys.stderr)
        return 1
    print(f"OK: all {len(GENERATORS)} standalone skill bundles match")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
