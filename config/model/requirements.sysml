// =============================================================================
// REQUIREMENTS — WHAT the system must achieve.
// =============================================================================
// This file DEFINES the constraints and goals your system must satisfy.
// Think of it as the "acceptance criteria" of SysML:
//   - requirement = a measurable goal (e.g., "top speed ≥ 200 km/h")
//   - constraint  = a boolean expression inside a requirement
//   - attribute   = a variable that the constraint references
//
// These requirements are REFERENCED by the other files:
//   - system.sysml uses "satisfy <Req> by <Part>" to claim a part
//     fulfills a requirement.
//
// ROLE IN THE SAC PIPELINE:
//   - syntax_check:     verifies this file has a package, balanced braces,
//                        and meaningful content.
//   - consistency_check: verifies every requirement referenced in a
//                        "satisfy" claim actually exists here.
//   - dependency_check:  verifies this file exists and is parseable.
//
// SYNTAX (SysML v2 textual notation):
//   - requirement <Name> { ... } defines a requirement.
//   - attribute <name> : <Type>; declares a variable.
//   - constraint <name> { <expression>; } defines the rule.
//   - Expressions use standard comparison: >=, <=, ==, !=, >, <.
//
// HOW TO USE:
//   1. Replace the placeholder requirement with your own.
//   2. Define the measurable goals your system must achieve.
//   3. These become the "acceptance criteria" checked by the pipeline.
// =============================================================================

// Import ScalarValues for primitive types (Real, Integer, Boolean, String).
private import ScalarValues::*;

// Package declaration — every SysML v2 file must have one.
package RequirementsModel {

    // ---- Placeholder — replace with your requirements ----

    // requirement: A measurable goal the system must achieve.
    // Example: requirement TopSpeed {
    //              attribute maxSpeed : Real;
    //              constraint c1 { maxSpeed >= 200; }
    //          }
    // This says: "the system must have a maximum speed of at least 200."
    requirement PlaceholderReq {
        // attribute: A variable that can be constrained.
        // Syntax: attribute <name> : <Type>;
        attribute attr1: Real;

        // constraint: A boolean expression that must evaluate to true.
        // Syntax: constraint <name> { <expression>; }
        constraint c1 { attr1 >= 0 }
    }
}
