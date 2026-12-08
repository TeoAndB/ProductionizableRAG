"""Print an env file for CI: every name in .env.example, empty values filled with a dummy (stage 04_ci).

    python3 -I _tools/dummy_env.py > ci.env
    docker compose -f infra/compose.yml --env-file ci.env config -q
Built from .env.example, so a new variable a compose file requires can never be forgotten here. No real secret
is ever involved. Standard library only.
"""

import sys
from pathlib import Path

EXAMPLE = Path(__file__).resolve().parents[1] / ".env.example"


def main() -> int:
    for line in EXAMPLE.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        print(f"{name}={value.strip() or 'ci-dummy-' + name.lower()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
