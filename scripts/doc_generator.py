"""Generates documentation summary for auto-discovered SysML models.
=============================================================
WHAT THIS SCRIPT DOES
---------------------
This is the simplest checker in the SAC pipeline.  It:
  1. Auto-discovers all *.sysml files in config/model/.
  2. Reads each file's metadata (size in bytes) and parsed contents.
  3. Generates a Markdown summary at pipeline/SAC/docs/system-summary.md.

No file list is needed — the generator discovers models automatically.

OUTPUT
------
pipeline/SAC/docs/system-summary.md

This file contains:
  - A header ("# System Summary")
  - A list of discovered model files with sizes and content summaries
  - "missing" if the model directory or files don't exist

The CI pipeline also captures this directory as an artifact so
developers can download the generated documentation.

EXTENDING
---------
To add richer documentation (e.g., listing all part-defs, requirements,
connections), enhance this script to use the SysML parser from
checker_utils.parse_sysml_file() and generate structured output.
The current version is intentionally minimal — it's a starting point
that proves the pipeline works end-to-end.
"""

import os
import sys

# Add scripts/ to path for sibling imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from checker_utils import parse_sysml_file

# Paths
MODEL_DIR = os.path.join("pipeline", "SAC", "config", "model")
OUTPUT_PATH = os.path.join("pipeline", "SAC", "docs", "system-summary.md")


def describe_file(path: str) -> str:
    """Return a human-readable description of a file.

    - "missing" if the file doesn't exist
    - "<size> bytes" with the file size otherwise
    """
    if not os.path.isfile(path):
        return "missing"
    size = os.path.getsize(path)
    return f"{size} bytes"


def discover_models(model_dir: str) -> list[str]:
    """Auto-discover all *.sysml files in *model_dir*."""
    import glob as _glob
    return sorted(_glob.glob(os.path.join(model_dir, "*.sysml")))


def main() -> int:
    """Generate the system-summary.md documentation file.

    Returns 0 on success (always, since this is a best-effort generator).
    """
    # Ensure the docs/ output directory exists
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    # Auto-discover model files
    model_paths = discover_models(MODEL_DIR)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as handle:
        handle.write("# System Summary\n\n")

        handle.write("## SysML Model Files\n")
        if not model_paths:
            handle.write(f"- *(no *.sysml files found in {MODEL_DIR})*\n")
        else:
            for path in model_paths:
                fname = os.path.basename(path)
                size_info = describe_file(path)
                # Try to parse for a richer summary
                model = parse_sysml_file(path)
                if model and model.package:
                    parts = len(model.part_defs)
                    reqs = len(model.requirements)
                    extras = []
                    if model.package:
                        extras.append(f"package: {model.package}")
                    if parts:
                        extras.append(f"{parts} part-def(s)")
                    if reqs:
                        extras.append(f"{reqs} requirement(s)")
                    handle.write(
                        f"- **{fname}**: {size_info}"
                        + (f" ({'; '.join(extras)})" if extras else "")
                        + "\n"
                    )
                else:
                    handle.write(f"- **{fname}**: {size_info}\n")

        handle.write("\n## Script Map\n")
        script_map = os.path.join("pipeline", "SAC", "config", "script-map.yaml")
        handle.write(f"- script-map.yaml: {describe_file(script_map)}\n")

    print(f"Wrote {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
