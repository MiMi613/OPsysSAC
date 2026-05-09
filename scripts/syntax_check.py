"""Syntax checks for SysML files — auto-discovery with optional patterns.
====================================================================
WHAT THIS CHECKER DOES
----------------------
Auto-discovers ALL *.sysml files in config/model/ and validates each:
  1. EXISTS and is non-empty.
  2. Can be PARSED by our lightweight SysML parser.
  3. Has a PACKAGE declaration (every SysML v2 file needs one).
  4. Has balanced BRACES (no unclosed { or unexpected }).
  5. Contains MEANINGFUL CONTENT (at least some parts, ports, or requirements).
  6. Optionally matches user-defined REGEX PATTERNS from the rules file.

No file list is needed — the checker discovers models automatically.

WHERE THE RULES LIVE
--------------------
pipeline/SAC/config/checks/syntax-rules.yaml  (OPTIONAL)

That file is entirely optional.  It only contains the `patterns:` section
for project-specific regex rules.  If the file is absent or empty, the
checker still runs with sensible defaults on all discovered files.

HOW IT WORKS
------------
1. Globs config/model/*.sysml to discover all model files.
2. For each discovered file:
   a. Check existence.
   b. Parse with parse_sysml_file() from checker_utils.
   c. Verify package declaration exists.
   d. Check brace matching.
   e. Summarize content (count parts, ports, requirements).
   f. Apply any custom regex patterns from the YAML config.
3. Report all results via checker_utils.report().

EXTENDING
---------
To add a new syntax check (e.g., "no duplicate part names"):
  1. Add a new function in this file.
  2. Call it in main() for each file entry.
  3. Optionally add configuration to syntax-rules.yaml.
"""

from __future__ import annotations

import os
import re
import sys

# Add the scripts/ directory to the import path so we can import
# checker_utils as a sibling module.  This works regardless of the
# CWD because we use __file__ to locate the scripts directory.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from checker_utils import (
    EXIT_OK,
    EXIT_ERROR,
    load_config,
    report,
    file_exists,
    parse_sysml_file,
)

# Paths
RULES_PATH = os.path.join(
    "pipeline", "SAC", "config", "checks", "syntax-rules.yaml"
)
MODEL_DIR = os.path.join("pipeline", "SAC", "config", "model")

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def discover_models(model_dir: str) -> list[str]:
    """Auto-discover all *.sysml files in *model_dir*.

    Returns a sorted list of absolute paths.  If no files are found,
    returns an empty list — the caller should report this as a failure.
    Engineer workflow: just drop .sysml files here, nothing else needed.
    """
    import glob as _glob
    return sorted(_glob.glob(os.path.join(model_dir, "*.sysml")))


def check_braces_match(filepath: str) -> tuple[bool, str]:
    """Check that `{}` pairs are balanced in *filepath*.

    Walks through every character, incrementing a depth counter for
    each `{` and decrementing for each `}`.  If depth ever goes
    negative, there's an unmatched closing brace.  If depth > 0 at
    the end, there's an unmatched opening brace.

    This is a simple syntactic check — it does NOT understand
    SysML scoping rules or string literals containing braces.
    """
    with open(filepath, "r", encoding="utf-8") as fh:
        text = fh.read()
    depth = 0
    for ch in text:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        if depth < 0:
            return False, "Unmatched closing brace"
    if depth != 0:
        return False, f"Unmatched opening brace (depth={depth})"
    return True, "OK"


def apply_patterns(filepath: str, patterns: list[dict]) -> list[tuple[str, bool, str]]:
    """Apply regex pattern checks from config against a file.

    Each pattern entry in the YAML looks like:
      - pattern: "^package \\w+"
        label: "Package declaration"
        severity: error  # or warning

    For each pattern, we search the file content with re.search.
    If the pattern is found, it passes.  If not found:
      - severity=error   → result is FAIL (passed=False)
      - severity=warning → result is WARN (passed=True, but noted)

    Invalid regex patterns are caught and reported as failures.
    """
    results: list[tuple[str, bool, str]] = []
    if not patterns:
        return results
    with open(filepath, "r", encoding="utf-8") as fh:
        text = fh.read()
    for entry in patterns:
        pattern = entry.get("pattern", "")
        label = entry.get("label", pattern)
        severity = entry.get("severity", "error")
        if severity not in ("error", "warning"):
            severity = "error"
        try:
            matched = bool(re.search(pattern, text, re.MULTILINE))
        except re.error as exc:
            # The regex itself is malformed — report as a failure
            results.append((label, False, f"Invalid regex: {exc}"))
            continue
        if matched:
            results.append((label, True, f"Pattern found ({severity})"))
        else:
            prefix = "WARN" if severity == "warning" else "FAIL"
            results.append((label, severity != "warning", f"{prefix}: pattern not found"))
    return results


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    """Run all syntax checks on auto-discovered model files.

    Returns EXIT_OK (0) if all files pass, EXIT_ERROR (2) otherwise.
    """
    config = load_config(RULES_PATH)
    results: list[tuple[str, bool, str]] = []

    # ---- Phase 1: Auto-discover model files ----
    paths = discover_models(MODEL_DIR)
    if not paths:
        results.append(
            ("Model discovery", False,
             f"No *.sysml files found in {MODEL_DIR}")
        )
        return report(results, "Syntax Check")

    results.append(
        ("Model discovery", True,
         f"Found {len(paths)} model file(s) in {MODEL_DIR}")
    )

    # ---- Phase 2: For each discovered file — existence, parse, structure ----
    for path in paths:
        fname = os.path.basename(path)

        # 1. EXISTENCE: does the file exist and have content?
        ok, msg = file_exists(path)
        if not ok:
            results.append((f"{fname} (exists)", ok, msg))
            continue  # skip further checks for missing files
        results.append((f"{fname} (exists)", True, "OK"))

        # 2. PARSING: can our lightweight parser understand it?
        model = parse_sysml_file(path)
        if model is None:
            results.append((f"{fname} (parse)", False, "Could not read file"))
            continue

        # 3. PACKAGE: every SysML v2 file should declare a package namespace
        if model.package:
            results.append((f"{fname} (package)", True, model.package))
        else:
            results.append((f"{fname} (package)", False, "Missing package declaration"))

        # 4. BRACES: balanced {} pairs ensure the file isn't syntactically broken
        braces_ok, braces_msg = check_braces_match(path)
        results.append((f"{fname} (braces)", braces_ok, braces_msg))

        # 5. CONTENT: a file with zero constructs is effectively empty
        parts = len(model.part_defs)
        ports = len(model.port_defs)
        reqs = len(model.requirements)
        if parts or ports or reqs:
            summary_parts = []
            if parts:
                summary_parts.append(f"{parts} part-def(s)")
            if ports:
                summary_parts.append(f"{ports} port-def(s)")
            if reqs:
                summary_parts.append(f"{reqs} requirement(s)")
            results.append((f"{fname} (content)", True, ", ".join(summary_parts)))
        else:
            results.append((f"{fname} (content)", False, "No parts, ports, or requirements found"))

        # 6. PATTERNS: apply any user-defined regex rules from the YAML config
        pattern_results = apply_patterns(path, config.get("patterns", []))
        results.extend(pattern_results)

    return report(results, "Syntax Check")


if __name__ == "__main__":
    raise SystemExit(main())
