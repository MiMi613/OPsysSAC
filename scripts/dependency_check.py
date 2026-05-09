"""Dependency checks for the SAC pipeline — config-driven with auto-discovery.
============================================================
WHAT THIS CHECKER DOES
----------------------
Before the pipeline can run any validation, it needs to verify that:
  1. The SCRIPT MAP (script-map.yaml) exists and contains all required keys.
  2. The mapped SCRIPT FILES actually exist on disk.
  3. Required CLI TOOLS (python3, pip3, node, npm) are available on PATH,
     detected from manifest files (requirements.txt, package.json).
  4. At least one SysML MODEL FILE is present in config/model/, and all
     discovered files are parseable with a package declaration.

This runs FIRST in the pipeline (stage: dependency-checks) so that
later stages can assume the environment is correctly set up.

WHERE THE RULES LIVE
--------------------
pipeline/SAC/config/checks/dependency-rules.yaml

That file defines:
  - required_script_keys: Keys that MUST exist in script-map.yaml.
  - ignore_dirs:          Directories to skip when scanning for manifests.
  - manifest_tools:       Manifest filename → required CLI tools.

HOW IT WORKS
------------
1. Load dependency-rules.yaml.
2. Check script-map.yaml exists.
3. Verify each required_script_key is mapped and the script file exists.
4. Walk the repo looking for package.json and requirements.txt.
5. For each manifest found, check that its required tools are on PATH.
6. Auto-discover all *.sysml in config/model/ and verify each is
   parseable with a package declaration.
7. Report all results via checker_utils.

WHY IT'S IMPORTANT
------------------
The dependency check is the "gate" that prevents cryptic failures later.
If script-map.yaml is missing a key, or a Python script was deleted,
or python3 isn't installed in the CI image — this checker catches it
with a clear, actionable error message.
"""

from __future__ import annotations

import os
import shutil
import sys

import yaml

# Shared engine – sibling module
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from checker_utils import EXIT_OK, EXIT_ERROR, load_config, report, file_exists, parse_sysml_file

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
RULES_PATH = os.path.join(
    "pipeline", "SAC", "config", "checks", "dependency-rules.yaml"
)
SCRIPT_MAP_PATH = os.path.join("pipeline", "SAC", "config", "script-map.yaml")
MODEL_DIR = os.path.join("pipeline", "SAC", "config", "model")


# ---------------------------------------------------------------------------
# Helpers (generic — not config-specific)
# ---------------------------------------------------------------------------


def find_manifests(root: str, filenames: list[str], ignore_dirs: set[str]) -> list[str]:
    """Walk *root* and return paths to any manifest files found.

    A "manifest" is a file that declares project dependencies:
      - requirements.txt / pyproject.toml / Pipfile → Python
      - package.json                               → Node.js
      - Gemfile                                    → Ruby
      - Cargo.toml                                 → Rust
      - go.mod                                     → Go
      - pom.xml / build.gradle                     → Java / JVM
      - CMakeLists.txt / Makefile                  → C / C++
      - Dockerfile                                 → Containers

    We walk the directory tree starting from *root* (typically the
    repository root), skipping directories in *ignore_dirs* (like
    .git, node_modules, __pycache__, target, vendor) to avoid false
    positives from vendored or installed dependencies.

    Returns a list of absolute paths to discovered manifest files.
    """
    matches: list[str] = []
    for base, dirs, files in os.walk(root):
        # Modify dirs in-place to skip ignored directories.
        # This prunes the walk — os.walk won't descend into them.
        dirs[:] = [d for d in dirs if d not in ignore_dirs]
        for name in filenames:
            if name in files:
                matches.append(os.path.join(base, name))
    return matches


def discover_model_files(model_dir: str) -> list[str]:
    """Auto-discover all *.sysml files in *model_dir*.

    Returns a sorted list of paths.  The engineer only needs to drop
    .sysml files here — no configuration required.
    """
    import glob as _glob
    return sorted(_glob.glob(os.path.join(model_dir, "*.sysml")))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> int:
    """Run all dependency checks.

    Returns EXIT_OK (0) if all dependencies are satisfied,
    EXIT_ERROR (2) if any are missing.
    """
    config = load_config(RULES_PATH)
    if not config:
        print("No dependency rules configured — nothing to check.", file=sys.stderr)
        return EXIT_OK

    # Use CheckRun for structured result accumulation
    from checker_utils import CheckRun
    run = CheckRun("Dependency Check")

    # ---- 1. Script map must exist ----
    # This is the central registry that maps logical names to script paths.
    # Without it, the pipeline can't resolve which script to run.
    if not os.path.isfile(SCRIPT_MAP_PATH):
        run.add("script-map.yaml", False, f"Not found: {SCRIPT_MAP_PATH}")
        return run.finish()

    with open(SCRIPT_MAP_PATH, "r", encoding="utf-8") as handle:
        script_map = yaml.safe_load(handle) or {}
    scripts = script_map.get("scripts", {})

    # ---- 2. Required script keys are mapped ----
    # Each key in required_script_keys must exist in script-map.yaml,
    # AND the file it points to must exist on disk.
    required_keys = config.get("required_script_keys", [])
    for key in required_keys:
        if key not in scripts:
            run.add(f"Script key: {key}", False, "Missing from script-map.yaml")
        elif not os.path.isfile(scripts[key]):
            run.add(f"Script file: {key}", False, f"Not found: {scripts[key]}")
        else:
            run.add(f"Script key: {key}", True, scripts[key])

    # ---- 3. System tools for detected manifests ----
    # We scan the repo for requirements.txt and package.json.
    # For each found, we check that the required CLI tools are on PATH.
    ignore_dirs = set(config.get("ignore_dirs", []))
    manifest_tools = config.get("manifest_tools", {})

    manifests = find_manifests(os.getcwd(), list(manifest_tools.keys()), ignore_dirs)
    required_tools: set[str] = set()
    for manifest in manifests:
        required_tools.update(manifest_tools.get(os.path.basename(manifest), []))

    for tool in sorted(required_tools):
        run.check_tool(tool)

    # ---- 4. SysML model file integrity (auto-discovered) ----
    # Auto-discover all *.sysml files in config/model/.  Each must be
    # parseable and contain at least a package declaration.
    model_paths = discover_model_files(MODEL_DIR)
    if not model_paths:
        run.add(
            "Model files", False,
            f"No *.sysml files found in {MODEL_DIR}"
        )
    else:
        run.add(
            "Model files", True,
            f"Found {len(model_paths)} file(s) in {MODEL_DIR}"
        )
        for path in model_paths:
            fname = os.path.basename(path)
            ok, msg = file_exists(path)
            if not ok:
                run.add(f"Config: {fname}", ok, msg)
                continue
            model = parse_sysml_file(path)
            if model is None:
                run.add(f"Config: {fname}", False, "Could not parse")
            elif not model.package:
                run.add(f"Config: {fname}", False, "Missing package declaration")
            else:
                details = []
                if model.part_defs:
                    details.append(f"{len(model.part_defs)} part-def(s)")
                if model.requirements:
                    details.append(f"{len(model.requirements)} requirement(s)")
                run.add(
                    f"Config: {fname}", True,
                    " | ".join(details) if details else "OK"
                )

    # ---- 5. Report and exit ----
    return run.finish()


if __name__ == "__main__":
    raise SystemExit(main())
