"""Consistency checks across SysML configs — content-driven auto-discovery.
==============================================================================
WHAT THIS CHECKER DOES
----------------------
Auto-discovers ALL *.sysml files in config/model/ and validates that
the model collection is internally CONSISTENT.  No per-file configuration
is needed — the checker aggregates declarations from every discovered
model and validates cross-references against that global universe.

Consistency means:
  - Every type REFERENCED anywhere (in part usages, port usages,
    attribute types) must be DECLARED as a part-def or port-def in
    at least one model (or be a SysML primitive).
  - Every requirement referenced in a "satisfy" claim must EXIST
    as a declared requirement in at least one model.
  - At least one parseable model file must exist.

WHERE THE RULES LIVE
--------------------
pipeline/SAC/config/checks/consistency-rules.yaml  (OPTIONAL)

That file is entirely optional.  Engineers only need to drop their
.sysml files in config/model/.  The YAML provides an extension point
for project-specific cross_reference rules if needed.

HOW IT WORKS
------------
1. Auto-discover all *.sysml files in config/model/ via glob.
2. Parse each into a SysMLModel.
3. Aggregate: collect ALL declarations (part-defs, port-defs,
   requirements) across ALL models into global "universe" sets.
4. For every type_ref across all models, verify it's in the
   universe of declared types + primitives.
5. For every satisfy claim, verify the requirement exists.
6. Run any user-defined cross_reference rules from the YAML.
7. Report results.
"""

from __future__ import annotations

import os
import sys

# Add scripts/ to path for sibling imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from checker_utils import (
    EXIT_OK,
    EXIT_ERROR,
    load_config,
    report,
    parse_all_configs,
    collect_all,
)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
RULES_PATH = os.path.join(
    "pipeline", "SAC", "config", "checks", "consistency-rules.yaml"
)
MODEL_DIR = os.path.join("pipeline", "SAC", "config", "model")

# SysML primitive types — these are built-in and never need explicit
# declaration in any model file.
_PRIMITIVES = {"Real", "Integer", "Boolean", "String", "Scalar", "Complex"}


# ---------------------------------------------------------------------------
# Content-driven cross-reference engine
# ---------------------------------------------------------------------------

def check_type_resolution(models: dict) -> list[tuple[str, bool, str]]:
    """Verify every type reference resolves to a declared type or primitive.

    Aggregates ALL part-def and port-def declarations across every
    discovered model, then checks every type_ref against that universe.
    """
    results: list[tuple[str, bool, str]] = []

    # Build the global universe of declared types
    declared = collect_all(models, "part_defs") | collect_all(models, "port_defs")
    allowed = declared | _PRIMITIVES

    # Collect every type reference across all models
    all_refs: set[str] = set()
    for model in models.values():
        all_refs.update(model.type_refs)

    if not declared:
        results.append(
            ("Type resolution", True,
             "No type declarations found — nothing to resolve against")
        )

    for ref in sorted(all_refs):
        if ref in allowed:
            results.append((f"Type: {ref}", True, "Declared"))
        else:
            results.append(
                (f"Type: {ref}", False,
                 f"'{ref}' is not declared as a part-def or port-def in any model")
            )

    if not results:
        results.append(("Type resolution", True, "No type references to check"))
    return results


def check_satisfy_resolution(models: dict) -> list[tuple[str, bool, str]]:
    """Verify every satisfy target exists as a declared requirement.

    Aggregates ALL requirement declarations and ALL satisfy claims
    across every model, then checks each satisfy target.
    """
    results: list[tuple[str, bool, str]] = []

    # Build the global universe of declared requirements
    all_reqs = collect_all(models, "requirements")

    # Collect every satisfy claim across all models
    all_satisfies: set[tuple[str, str]] = set()
    for model in models.values():
        all_satisfies.update(model.satisfies)

    if not all_satisfies:
        results.append(("Satisfy resolution", True, "No satisfy claims to check"))
        return results

    for req, part in sorted(all_satisfies):
        if req in all_reqs:
            results.append(
                (f"Satisfy: {req} by {part}", True, "Requirement exists")
            )
        else:
            results.append(
                (f"Satisfy: {req} by {part}", False,
                 f"Requirement '{req}' is not declared in any model")
            )

    return results


# ---------------------------------------------------------------------------
# User-defined cross-reference rules (from YAML)
# ---------------------------------------------------------------------------

def run_yaml_cross_references(
    models: dict, config: dict
) -> list[tuple[str, bool, str]]:
    """Run optional user-defined cross-reference rules from the YAML config.

    Each entry in cross_references specifies a source file, target file,
    and rule type.  The checker verifies that part-defs declared in the
    source are also declared in the target.
    """
    results: list[tuple[str, bool, str]] = []

    for entry in config.get("cross_references", []):
        rule_type = entry.get("type", "unknown")
        src = entry.get("source", "")
        tgt = entry.get("target", "")
        desc = entry.get(
            "description",
            f"{rule_type}: {os.path.basename(src)} → {os.path.basename(tgt)}",
        )

        src_file = os.path.basename(src) if src else None
        tgt_file = os.path.basename(tgt) if tgt else None

        if not src_file or not tgt_file:
            results.append((desc, False, "Invalid source/target paths"))
            continue

        src_model = models.get(src_file)
        tgt_model = models.get(tgt_file)

        if src_model is None:
            results.append((desc, True, f"Source '{src_file}' not present — skipped"))
            continue
        if tgt_model is None:
            results.append((desc, True, f"Target '{tgt_file}' not present — skipped"))
            continue

        for name in sorted(set(src_model.part_defs)):
            if name in set(tgt_model.part_defs):
                results.append(
                    (f"{desc}: {name}", True, f"Declared in {tgt_file}")
                )
            else:
                results.append(
                    (f"{desc}: {name}", False, f"Not declared in {tgt_file}")
                )

    return results


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    """Run all consistency checks.

    Returns EXIT_OK (0) if the model is consistent, EXIT_ERROR (2) otherwise.
    """
    config = load_config(RULES_PATH)
    results: list[tuple[str, bool, str]] = []

    # ---- Phase 1: Auto-discover and parse all models ----
    models = parse_all_configs(MODEL_DIR)

    if not models:
        results.append(
            ("Model discovery", False,
             f"No parseable *.sysml files found in {MODEL_DIR}")
        )
        return report(results, "Consistency Check")

    # Report what was discovered
    for fname in sorted(models.keys()):
        model = models[fname]
        parts = len(model.part_defs)
        ports = len(model.port_defs)
        reqs = len(model.requirements)
        details = []
        if parts:
            details.append(f"{parts} part-def(s)")
        if ports:
            details.append(f"{ports} port-def(s)")
        if reqs:
            details.append(f"{reqs} requirement(s)")
        results.append(
            (f"Discovered: {fname}", True, ", ".join(details) if details else "parsed")
        )

    # ---- Phase 2: Content-driven built-in rules ----
    results.extend(check_type_resolution(models))
    results.extend(check_satisfy_resolution(models))

    # ---- Phase 3: Optional user-defined rules from YAML ----
    results.extend(run_yaml_cross_references(models, config))

    return report(results, "Consistency Check")


if __name__ == "__main__":
    raise SystemExit(main())