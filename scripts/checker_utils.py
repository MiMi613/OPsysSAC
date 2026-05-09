"""Shared engine for SAC pipeline checkers.
============================================
ARCHITECTURE
------------
All check scripts (syntax_check, consistency_check, dependency_check)
follow the SAME pattern:

  1. Auto-discover *.sysml files in config/model/  → WHAT to check
  2. Run generic check functions                   → HOW to check
  3. Report results with structured output         → CI-friendly logs

Engineers only need to drop their SysML files in config/model/ — the
pipeline discovers and validates everything automatically.  Optional
YAML files in config/checks/ provide extension points for project-specific
rules (regex patterns, custom cross-references).

WHAT THIS MODULE PROVIDES
-------------------------
- Config loading (YAML → dict)
- Primitive check helpers (file_exists, tool_available, etc.)
- Structured result reporting (report, CheckResult, CheckRun)
- A best-effort SysML v2 text parser (parse_sysml_file)
- Bulk parsing with auto-discovery (parse_all_configs)
- Cross-model aggregation (collect_all)

EXIT CODE CONVENTION
--------------------
All scripts use the same exit codes so the CI pipeline can interpret
results consistently:
  0 (EXIT_OK)    = all checks passed
  2 (EXIT_ERROR) = one or more checks failed

We deliberately avoid exit code 1, which some shells reserve for
general errors, to keep the signal clean.

SYSML V2 TEXT FORMAT (WHAT THE PARSER UNDERSTANDS)
--------------------------------------------------
The SysML v2 textual notation is a human-readable alternative to XMI.
Our parser handles the following constructs:

  package <Name> { ... }
      Top-level namespace declaration.

  part def <Name>;
  part def <Name> { ... }
      Part definition — a reusable building block type.

  port def <Name>;
      Port definition — an interface point on a part.

  requirement <Name> { ... }
      A requirement with optional constraint/attribute body.

  constraint <Name> { <expression>; }
      A boolean expression that must hold true.

  attribute <name> : <Type>;
      Declares a typed attribute (inside a part def or requirement).

  attribute <name> = <value>;
      Assigns a concrete value to an attribute.

  part <name> : <Type>;
      Part usage — instantiates a part-def as a concrete part.

  port <name> : <Type>;
      Port usage — instantiates a port-def on a part.

  connect <src.port> to <dst.port>;
      Connection between two ports.

  satisfy <RequirementName> by <PartName>;
      Claims that a part satisfies a requirement.

PARSER LIMITATIONS (by design)
------------------------------
- Comments (// ...) are stripped before parsing.
- Nested braces are NOT fully parsed — only top-level constructs.
- No semantic validation (e.g., duplicate names are not flagged).
- Unrecognised constructs are silently skipped.
- The parser is "best-effort": it extracts whatever it can and returns
  a SysMLModel with the gathered data.  This keeps the system resilient
  when SysML files contain constructs the parser doesn't understand yet.

HOW TO EXTEND
-------------
To add a new SysML construct to the parser:
  1. Add a field to the SysMLModel dataclass.
  2. Add a regex in parse_sysml_file() to capture it.
  3. Update checkers that need the new data.

To add a new checker script:
  1. Create a new .py file in scripts/.
  2. Import the helpers from this module.
  3. Create a YAML rules file in config/checks/.
  4. Register the mapping in config/script-map.yaml.
"""
from __future__ import annotations

import os
import sys
from typing import Any

import yaml

# ---------------------------------------------------------------------------
# Exit codes (follows resolve_script.py convention)
# ---------------------------------------------------------------------------
# 0 = all checks passed, pipeline continues
# 2 = one or more checks failed, pipeline should stop
# (We skip 1 because many shells use it for generic errors.)
EXIT_OK = 0
EXIT_ERROR = 2

# ---------------------------------------------------------------------------
# Config loading
# ---------------------------------------------------------------------------
# Every checker starts by loading its YAML rules file.  If the file is
# missing, we return an empty dict so the checker can degrade gracefully
# (useful for optional configs) or report a clear error.


def load_config(path: str) -> dict[str, Any]:
    """Load a YAML configuration file.

    The YAML file defines WHAT to check (e.g., which files must exist,
    which patterns to search for, which cross-references to validate).
    This function handles the boilerplate of opening, parsing, and
    error-handling the YAML.

    Returns an empty dict if the file does not exist (so checks can
    degrade gracefully when a config is optional).
    """
    if not os.path.isfile(path):
        print(f"[WARN] Config file not found: {path}", file=sys.stderr)
        return {}
    with open(path, "r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


# ---------------------------------------------------------------------------
# Primitive check helpers – reusable across all checkers
# ---------------------------------------------------------------------------
# Each helper returns (passed: bool, message: str).  This uniform
# signature lets the report() function handle ANY kind of check result.


def file_exists(path: str) -> tuple[bool, str]:
    """Check that a file exists AND is non-empty.

    Returns (True, "OK") if the file is present with content,
    or (False, reason) if it's missing or empty.

    An empty file is treated as a failure because SysML config files
    must contain actual model content — a zero-byte file means the
    developer hasn't populated the template yet.
    """
    if not os.path.isfile(path):
        return False, f"Not found: {path}"
    if os.path.getsize(path) == 0:
        return False, f"Empty: {path}"
    return True, "OK"


def files_exist(paths: list[str]) -> list[tuple[str, bool, str]]:
    """Bulk-check file existence. Returns [(label, passed, message), ...].

    Convenience wrapper for when you have a list of paths and want
    results in one call.  Each result tuple uses the path itself as
    the label (for display in CI logs).
    """
    results: list[tuple[str, bool, str]] = []
    for p in paths:
        ok, msg = file_exists(p)
        results.append((p, ok, msg))
    return results


def tool_available(tool: str) -> tuple[bool, str]:
    """Check whether a CLI tool is available on the system PATH.

    Uses shutil.which() which searches the PATH environment variable,
    the same way a shell would resolve a command name.
    Returns (True, "Found: <tool>") or (False, "Missing: <tool>").
    """
    import shutil

    if shutil.which(tool):
        return True, f"Found: {tool}"
    return False, f"Missing: {tool}"


# ---------------------------------------------------------------------------
# Result reporting – structured output for CI logs
# ---------------------------------------------------------------------------
# The report() function is the final step of every checker.  It prints
# a human-readable summary in CI-friendly format and returns the
# appropriate exit code so the GitLab pipeline can react to failures.


def report(
    results: list[tuple[str, bool, str]],
    checker_name: str = "Checker",
) -> int:
    """Print a summary of check results and return an exit code.

    The output format is designed to be scannable in GitLab CI job logs:
      - A header banner showing the checker name and pass/fail counts.
      - One line per failed check with the label and reason.
      - A final summary line.

    Parameters
    ----------
    results : list of (label, passed, message)
        Each tuple represents one discrete check.  The 'label' is the
        human-readable name (e.g., "requirements.sysml (exists)"),
        'passed' is True/False, and 'message' gives detail.
    checker_name : str
        Human-readable name for the check stage (e.g., "Syntax Check",
        "Consistency Check").  Printed in the header banner.

    Returns
    -------
    int
        EXIT_OK (0) if all checks passed, EXIT_ERROR (2) if any failed.
        The caller should pass this to sys.exit().
    """
    total = len(results)
    # Separate failures from passes using a list comprehension
    failed = [(label, msg) for label, ok, msg in results if not ok]
    passed_count = total - len(failed)

    # Print a banner so the result stands out in CI logs
    print(f"\n{'='*60}")
    print(f"  {checker_name} — {passed_count}/{total} passed")
    print(f"{'='*60}")

    if failed:
        for label, msg in failed:
            print(f"  [FAIL] {label}  →  {msg}")
        print(f"\n{len(failed)} check(s) FAILED.\n")
        return EXIT_ERROR

    print("  All checks passed.\n")
    return EXIT_OK


# ---------------------------------------------------------------------------
# Structured-result builder (for programmatic use)
# ---------------------------------------------------------------------------
# The CheckResult and CheckRun classes offer an object-oriented
# alternative to raw tuples.  Checkers that perform many checks
# (like dependency_check.py) use CheckRun to accumulate results
# incrementally, then call .finish() to report and exit.
#
# Usage pattern:
#   run = CheckRun("Dependency Check")
#   run.check_file("path/to/file.sysml", "My model")
#   run.check_tool("python3")
#   return run.finish()


class CheckResult:
    """A single check result with structured fields.

    Attributes:
        name:   Human-readable label (e.g., "requirements.sysml (exists)")
        passed: True if the check succeeded
        detail: Human-readable explanation (e.g., "OK" or "Not found")
    """

    def __init__(self, name: str, passed: bool, detail: str = ""):
        self.name = name
        self.passed = passed
        self.detail = detail

    def as_tuple(self) -> tuple[str, bool, str]:
        """Convert to the (label, passed, message) tuple format used by report()."""
        return (self.name, self.passed, self.detail)


class CheckRun:
    """Collect results from multiple checks.

    This is the main entry point for checkers that want structured
    result accumulation.  Call .add() for each individual check,
    or use the convenience methods .check_file() and .check_tool().
    When done, call .finish() to print the report and get the exit code.
    """

    def __init__(self, name: str = "Checker"):
        self.name = name
        self.results: list[CheckResult] = []

    def add(self, name: str, passed: bool, detail: str = "") -> CheckResult:
        """Add a generic check result. Returns the CheckResult for further use."""
        r = CheckResult(name, passed, detail)
        self.results.append(r)
        return r

    def check_file(self, path: str, label: str | None = None) -> bool:
        """Convenience: add a file-existence check in one call.

        Uses file_exists() internally.  The 'label' is what appears
        in the report; if omitted, the file path is used.
        Returns True if the file exists and is non-empty.
        """
        ok, msg = file_exists(path)
        self.add(label or path, ok, msg)
        return ok

    def check_tool(self, tool: str) -> bool:
        """Convenience: add a tool-availability check in one call.

        Uses shutil.which() internally.
        Returns True if the tool is found on PATH.
        """
        ok, msg = tool_available(tool)
        self.add(tool, ok, msg)
        return ok

    def as_tuples(self) -> list[tuple[str, bool, str]]:
        """Convert all accumulated results to the tuple format for report()."""
        return [r.as_tuple() for r in self.results]

    def finish(self) -> int:
        """Report results and return exit code.

        Call this once at the end of your checker's main() function.
        The return value should be passed to sys.exit().
        """
        return report(self.as_tuples(), self.name)


# ---------------------------------------------------------------------------
# Lightweight SysML v2 text parser
# ---------------------------------------------------------------------------
# SysML v2 has a textual notation (as opposed to the older XML/XMI format).
# This parser extracts structural elements from .sysml text files using
# regular expressions.  It is NOT a full SysML compiler — it's a pragmatic
# tool for CI-level validation.
#
# The parser understands these SysML v2 constructs:
#   package <Name> { ... }          — namespace declaration
#   part def <Name>;                — part type definition
#   port def <Name>;                — port type definition
#   requirement <Name> { ... }      — requirement definition
#   constraint <Name> { <expr>; }   — constraint on a requirement
#   attribute <name> : <Type>;       — typed attribute declaration
#   attribute <name> = <value>;      — attribute value assignment
#   part <name> : <Type>;            — part usage (instance of a part-def)
#   port <name> : <Type>;            — port usage (instance of a port-def)
#   connect <src.port> to <dst.port>; — connection between ports
#   satisfy <Req> by <Part>;         — satisfaction claim
#
# PARSING STRATEGY:
# 1. Strip single-line comments (// ...) so they don't confuse regexes.
# 2. Apply individual regexes for each construct.
# 3. Collect everything into a SysMLModel dataclass.
# 4. Track type_refs: every time a type name is referenced
#    (e.g., in "part motor : ElectricMotor"), we record "ElectricMotor"
#    so consistency checks can verify the type was declared.

import re
from dataclasses import dataclass, field


@dataclass
class SysMLModel:
    """Parsed contents of a single SysML v2 text file.

    This is the "intermediate representation" (IR) that all checkers
    consume.  After parsing, checkers can query the model's fields
    to validate structure, cross-references, and completeness.

    Attributes:
        filepath:         Original file path (for error messages).
        package:          Package name (e.g., "TypesModel").
        part_defs:        Names of all "part def" declarations.
        port_defs:        Names of all "port def" declarations.
        requirements:     Names of all "requirement" declarations.
        constraints:      (name, expression) tuples for constraints.
        attributes:       (name, type) tuples for declared attributes.
        attribute_values: (name, value) tuples for assigned values.
        part_usages:      (name, type) tuples for part instances.
        port_usages:      (name, type) tuples for port instances.
        connections:      (from_port, to_port) tuples for connections.
        satisfies:        (requirement, part) tuples for satisfy claims.
        type_refs:        Set of ALL type names referenced anywhere.
                          Used by consistency checks to ensure every
                          referenced type was declared somewhere.
    """
    filepath: str = ""
    package: str = ""
    part_defs: list[str] = field(default_factory=list)       # "ElectricMotor"
    port_defs: list[str] = field(default_factory=list)       # "PowerPort"
    requirements: list[str] = field(default_factory=list)    # "TopSpeed"
    constraints: list[tuple[str, str]] = field(default_factory=list)  # (name, expr)
    attributes: list[tuple[str, str]] = field(default_factory=list)   # (name, type)
    attribute_values: list[tuple[str, str]] = field(default_factory=list)  # (name, value)
    part_usages: list[tuple[str, str]] = field(default_factory=list)   # (name, type)
    port_usages: list[tuple[str, str]] = field(default_factory=list)   # (name, type)
    connections: list[tuple[str, str]] = field(default_factory=list)  # (from, to)
    satisfies: list[tuple[str, str]] = field(default_factory=list)    # (req, part)
    type_refs: set[str] = field(default_factory=set)         # all type names referenced


def parse_sysml_file(filepath: str) -> SysMLModel | None:
    """Parse a SysML v2 text file into a SysMLModel.

    Returns None if the file cannot be read.  Parsing is best-effort:
    unrecognised constructs are silently skipped so the model always
    contains whatever could be extracted.

    STEP-BY-STEP:
    1. Read the file content.
    2. Strip single-line comments (// ...) from each line.
       This prevents commented-out code from being parsed as real constructs.
    3. Extract the package declaration (e.g., "package TypesModel").
    4. Extract all part-def, port-def, requirement, constraint declarations.
    5. Extract attribute declarations (name: Type) and value assignments (name = value).
    6. Extract part/port usages (instances referencing declared types).
    7. Extract connections and satisfy claims.
    8. Track all type references in type_refs set for consistency validation.
    """
    if not os.path.isfile(filepath):
        return None

    with open(filepath, "r", encoding="utf-8") as fh:
        text = fh.read()

    # Strip single-line comments: remove everything from // to end of line.
    # This is essential because SysML v2 uses // for comments, and commented-out
    # declarations would otherwise be picked up by our regexes.
    lines = [re.sub(r"//.*", "", line).strip() for line in text.splitlines()]
    clean = "\n".join(lines)

    model = SysMLModel(filepath=filepath)

    # ---- package ----
    # Matches: package TypesModel
    # The package name becomes the namespace identifier for the model.
    pkg_match = re.search(r"package\s+(\w+)", clean)
    if pkg_match:
        model.package = pkg_match.group(1)

    # ---- part def (with optional body) ----
    # Matches: part def ElectricMotor
    #          part def ElectricMotor { ... }
    # Part-defs define reusable types.  They are the "classes" of SysML.
    for name in re.findall(r"part\s+def\s+(\w+)", clean):
        model.part_defs.append(name)

    # ---- port def ----
    # Matches: port def PowerPort
    # Port-defs define interface points that parts expose.
    for name in re.findall(r"port\s+def\s+(\w+)", clean):
        model.port_defs.append(name)

    # ---- requirement ----
    # Matches: requirement TopSpeed { ... }
    # Requirements define WHAT the system must achieve.
    for name in re.findall(r"requirement\s+(\w+)", clean):
        model.requirements.append(name)

    # ---- constraint (name + body expression) ----
    # Matches: constraint c1 { speed <= 250; }
    # Constraints are boolean expressions inside requirements.
    # We capture both the constraint name and the expression body.
    for name, body in re.findall(r"constraint\s+(\w+)\s*\{([^}]*)\}", clean):
        model.constraints.append((name, body.strip()))

    # ---- attribute declarations (name : Type) ----
    # Matches: attribute maxSpeed : Real
    # These declare a typed attribute within a part-def or requirement.
    # The type (e.g., "Real") is added to type_refs for consistency checking.
    for name, atype in re.findall(r"attribute\s+(\w+)\s*:\s*(\w+)", clean):
        model.attributes.append((name, atype))
        model.type_refs.add(atype)

    # ---- attribute values (name = value) ----
    # Matches: attribute maxSpeed = 250.0
    # These assign concrete values to attributes.
    for name, val in re.findall(r"attribute\s+(\w+)\s*=\s*([^;{}]+)", clean):
        model.attribute_values.append((name, val.strip()))

    # ---- part usages (name : Type) ----
    # Matches: part motor : ElectricMotor
    # Part usages instantiate a part-def as a concrete part.
    # The type (e.g., "ElectricMotor") must have been declared as a part-def.
    for name, ptype in re.findall(r"part\s+(\w+)\s*:\s*(\w+)", clean):
        model.part_usages.append((name, ptype))
        model.type_refs.add(ptype)

    # ---- port usages (name : Type) ----
    # Matches: port power : PowerPort
    # Port usages instantiate a port-def on a specific part.
    for name, pkind in re.findall(r"port\s+(\w+)\s*:\s*(\w+)", clean):
        model.port_usages.append((name, pkind))
        model.type_refs.add(pkind)

    # ---- connect a.b to c.d ----
    # Matches: connect motor.power to battery.output
    # Connections link ports together to form system topology.
    for src, dst in re.findall(r"connect\s+([\w.]+)\s+to\s+([\w.]+)", clean):
        model.connections.append((src, dst))

    # ---- satisfy Req by Part ----
    # Matches: satisfy TopSpeed by MotorController
    # A satisfy claim states that a part fulfills a requirement.
    for req, part in re.findall(r"satisfy\s+(\w+)\s+by\s+(\w+)", clean):
        model.satisfies.append((req, part))

    return model


def parse_all_configs(config_dir: str = "pipeline/SAC/config/model") -> dict[str, SysMLModel]:
    """Parse all *.sysml files under *config_dir* via auto-discovery.

    This is the primary entry point for checkers that need to reason
    across ALL model files simultaneously.  The checker aggregates
    declarations from every discovered model and validates cross-references
    against that global universe — no per-file configuration needed.

    Engineer workflow: drop .sysml files in config/model/, commit, done.

    Returns a dict mapping filename → SysMLModel.  Files that fail
    to parse (missing, unreadable) are silently omitted — the caller
    should check for expected keys.
    """
    models: dict[str, SysMLModel] = {}
    import glob as _glob
    for path in sorted(_glob.glob(os.path.join(config_dir, "*.sysml"))):
        model = parse_sysml_file(path)
        if model:
            models[os.path.basename(path)] = model
    return models


def collect_all(model_map: dict[str, SysMLModel], attr: str) -> set[str]:
    """Collect all values of *attr* across every model in *model_map*.

    Useful for aggregating data across multiple SysML files.  For example:
      collect_all(models, "requirements") → set of all requirement names
      collect_all(models, "part_defs")    → set of all part-def names

    The 'attr' parameter is the name of a SysMLModel attribute (e.g.,
    "part_defs", "requirements", "port_defs").
    """
    items: set[str] = set()
    for m in model_map.values():
        items.update(getattr(m, attr, []))
    return items
