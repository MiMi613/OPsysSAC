// =============================================================================
// TYPES — WHAT building blocks exist.
// =============================================================================
// This file DECLARES the reusable types in your system model.
// Think of it as the "class definitions" of SysML:
//   - part def = a reusable component type (like a class)
//   - port def = an interface point on a part (like a method signature)
//
// These types are REFERENCED by the other two files:
//   - components.sysml uses them in "part <name> : <Type>" usages
//   - requirements.sysml uses them in attribute types
//
// ROLE IN THE SAC PIPELINE:
//   - syntax_check:     verifies this file has a package, balanced braces,
//                        and meaningful content.
//   - consistency_check: verifies every type USED elsewhere is DECLARED here.
//   - dependency_check:  verifies this file exists and is parseable.
//
// SYNTAX (SysML v2 textual notation):
//   - Comments start with // (single-line only).
//   - import <Package>::*; brings in a package (e.g., ScalarValues for Real).
//   - package <Name> { ... } declares a namespace.
//   - part def <Name>; declares a part type.
//   - part def <Name> { ... } declares a part type with attributes/ports.
//   - port def <Name>; declares a port type.
//   - attribute <name> : <Type>; declares a typed attribute.
//   - attribute <name> = <value>; assigns a value.
//
// HOW TO USE:
//   1. Replace the placeholder types with your own.
//   2. Define all part-defs and port-defs your system needs.
//   3. These become the "allowed types" that components.sysml can use.
// =============================================================================

// Import ScalarValues for primitive types (Real, Integer, Boolean, String).
// The 'private' keyword means this import is only visible within this file.
private import ScalarValues::*;

// Package declaration — every SysML v2 file must have one.
// The package name is used for namespacing and is checked by the pipeline.
package TypesModel {

    // ---- Placeholder — replace with your types ----

    // part def: Declares a reusable part type.
    // Example: part def ElectricMotor;
    //          part def Battery { attribute capacity : Real; }
    part def PlaceholderPart;

    // port def: Declares a reusable port (interface) type.
    // Example: port def PowerPort;
    //          port def DataPort { attribute bandwidth : Real; }
    port def PlaceholderPort;
}
