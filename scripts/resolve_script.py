"""Resolves script paths from the template script map.
===================================================
PURPOSE
-------
This script is the BRIDGE between the GitLab CI pipeline (.yml) and the
actual Python check scripts.  The CI pipeline doesn't hardcode script
paths — instead it calls this resolver to look them up dynamically.

WHY THIS EXISTS
---------------
The GitLab CI pipeline (system-as-code-draft.gitlab-ci.yml) uses this
pattern for every job:

  python3 "$(python3 pipeline/SAC/scripts/resolve_script.py dependency_check)"

This runs resolve_script.py, which:
  1. Reads config/script-map.yaml
  2. Looks up the key "dependency_check"
  3. Prints the mapped path, e.g. "pipeline/SAC/scripts/dependency_check.py"
  4. That path is then used as the argument to the outer python3 call

The result: developers can move or rename scripts without editing the
CI pipeline — they only need to update script-map.yaml.

HOW TO ADD A NEW SCRIPT
-----------------------
1. Create your new .py script in pipeline/SAC/scripts/.
2. Add a mapping in pipeline/SAC/config/script-map.yaml:
     scripts:
       my_new_check: "pipeline/SAC/scripts/my_new_check.py"
3. Call it from CI:
     python3 "$(python3 pipeline/SAC/scripts/resolve_script.py my_new_check)"

EXIT CODES
----------
0 = success (printed the resolved path to stdout)
2 = error (missing key, missing file, wrong usage)
   Note: exit code 2 matches EXIT_ERROR in checker_utils.py so the CI
   pipeline sees a consistent failure signal.
"""

import os
import sys

import yaml

# Path to the script map, relative to the repository root.
# The CI pipeline always runs from the repo root.
MAP_PATH = os.path.join("pipeline", "SAC", "config", "script-map.yaml")


def main() -> int:
    # We expect exactly one argument: the script key to look up
    if len(sys.argv) != 2:
        print("Usage: resolve_script.py <script-key>", file=sys.stderr)
        print("Example: resolve_script.py syntax_check", file=sys.stderr)
        return 2

    key = sys.argv[1]

    # If the script-map.yaml itself is missing, fail early
    if not os.path.isfile(MAP_PATH):
        print(f"Script map not found: {MAP_PATH}", file=sys.stderr)
        return 2

    # Load the YAML mapping
    with open(MAP_PATH, "r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    # Look up the key under the 'scripts' top-level key
    scripts = data.get("scripts", {})
    path = scripts.get(key)

    # Key not found in the map
    if not path:
        print(f"Missing script mapping for: {key}", file=sys.stderr)
        print(f"Available keys: {list(scripts.keys())}", file=sys.stderr)
        return 2

    # Key found but the target file doesn't exist on disk
    if not os.path.isfile(path):
        print(f"Mapped script not found: {path}", file=sys.stderr)
        return 2

    # Success: print the resolved path to stdout.
    # The CI pipeline captures this with $(...) and uses it as the
    # script argument to python3.
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
