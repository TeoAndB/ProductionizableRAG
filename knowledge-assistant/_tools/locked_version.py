"""Print the version of one package pinned in poetry.lock (deployment stage 04_ci).

    python -I _tools/locked_version.py ruff        -> 0.17.6
CI installs that exact version, so a lint job and the pre-commit hook never disagree. Standard library only.
"""

import sys
import tomllib
from pathlib import Path

LOCK = Path(__file__).resolve().parents[1] / "poetry.lock"


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    packages = tomllib.loads(LOCK.read_text())["package"]
    for package in packages:
        if package["name"] == argv[0]:
            print(package["version"])
            return 0
    print(f"{argv[0]} is not in poetry.lock", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
