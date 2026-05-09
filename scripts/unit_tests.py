"""Placeholder unit tests for SysML configs.
=============================================
WHAT THIS SCRIPT DOES
---------------------
Currently, this is a minimal smoke test that verifies the three
required SysML config files exist and are non-empty.

In the future, this script should be extended with REAL structural
validation of the SysML models, including:
  - Verifying that all referenced types are declared.
  - Checking constraint expressions are syntactically valid.
  - Validating that part usages have compatible port connections.
  - Enforcing naming conventions (e.g., PascalCase for types).

WHERE REAL TESTS GO
-------------------
pipeline/SAC/tests/  — this directory is reserved for test assets.
Currently empty, but developers can add:
  - Test .sysml files with known-good/known-bad examples.
  - Unit test scripts that run with pytest or unittest.
  - Test data fixtures for validation scenarios.

HOW IT RUNS IN CI
-----------------
The CI pipeline runs this via:
  python3 "$(python3 pipeline/SAC/scripts/resolve_script.py unit_tests)"

Exit code 2 means test failure (same convention as all checkers).
Exit code 0 means all tests passed.

WHY IT'S A PLACEHOLDER
----------------------
Full SysML structural validation requires a proper SysML parser
that understands the complete SysML v2 metamodel.  Our lightweight
regex-based parser (in checker_utils.py) is sufficient for CI-level
checks but not for comprehensive semantic validation.

When a proper SysML v2 parser is available (e.g., SysIDE, pilot-link,
or a future open-source implementation), this script should be updated
to use it for deep structural validation.
"""

import os
import sys

# Paths to the three required SysML config files
COMPONENTS_PATH = os.path.join("pipeline", "SAC", "config", "components.sysml")
REQUIREMENTS_PATH = os.path.join("pipeline", "SAC", "config", "requirements.sysml")
SYSTEM_PATH = os.path.join("pipeline", "SAC", "config", "system.sysml")


def main() -> int:
    """Run all unit tests.

    Returns 0 if all tests pass, 2 if any test fails.
    """
    # Each config file is a "test case": it must exist and be non-empty
    configs = [
        ("Requirements", REQUIREMENTS_PATH),
        ("Types", SYSTEM_PATH),
        ("Specs", COMPONENTS_PATH),
    ]

    failed = False
    for label, path in configs:
        if not os.path.isfile(path):
            print(f"Missing {label} file: {path}", file=sys.stderr)
            failed = True
        elif os.path.getsize(path) == 0:
            print(f"Empty {label} file: {path}", file=sys.stderr)
            failed = True

    if failed:
        return 2  # EXIT_ERROR convention

    print("Unit tests passed (SysML parsing not configured).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
