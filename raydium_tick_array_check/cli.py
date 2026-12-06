import sys
from typing import List, Optional

from . import rules
from .checks import render, run_checks
from .model import parse_snapshot, show


def fail(line: str) -> int:
    sys.stderr.write(line + chr(10))
    return 2


def read(path: str) -> Optional[bytes]:
    try:
        if path == "-":
            return sys.stdin.buffer.read(rules.MAX_BYTES + 1)
        with open(path, "rb") as fh:
            return fh.read(rules.MAX_BYTES + 1)
    except OSError:
        return None


def main(argv: List[str]) -> int:
    if len(argv) != 1 or argv[0] == "" or (argv[0].startswith("-") and argv[0] != "-"):
        return fail(rules.USAGE)
    blob = read(argv[0])
    if blob is None:
        return fail("error: %s: cannot read the file" % show(argv[0]))
    snap, problem = parse_snapshot(blob)
    if snap is None:
        return fail("error: %s: %s" % (show(argv[0]), problem))
    found = run_checks(snap)
    sys.stdout.write(render(found))
    return 1 if found else 0


def main_cli() -> int:
    """Console-script entry point: run main() on the process arguments."""
    return main(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
