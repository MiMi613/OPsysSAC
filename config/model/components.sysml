// =============================================================================
// SPECS — WHAT each type must expose.
// =============================================================================
// This file DEFINES the specifications for each part type declared in
// system.sysml.  Think of it as the "interface contracts" of SysML:
//   - Each part-def here specifies what attributes and ports a type
//     MUST expose.
//   - Developer designs (not in this template) provide concrete VALUES
//     for these attributes.
//
// Relationship to the other files:
//   - system.sysml:       DECLARES what types exist (the "inventory").
//   - requirements.sysml: DEFINES what the system must achieve.
//   - components.sysml:   SPECIFIES what each type must expose
//                          (the "contract" each type must fulfill).
//
// ROLE IN THE SAC PIPELINE:
//   - syntax_check:     verifies this file has a package, balanced braces,
//                        and meaningful content.
//   - consistency_check: verifies every part-def and port-def used here
//                        is DECLARED in system.sysml.
//   - dependency_check:  verifies this file exists and is parseable.
//
// SYNTAX (SysML v2 textual notation):
//   - part def <Name> { ... } defines a typed part with attributes and ports.
//   - port <name> : <PortType>; adds a port to the part.
//   - attribute <name> : <Type>; adds a typed attribute.
//   - attribute <name> = <value>; assigns a default value.
//   - The <PortType> and attribute <Type> must be declared in system.sysml.
//
// HOW TO USE:
//   1. Replace the placeholder spec with your own.
//   2. For each part-def declared in system.sysml, create a part-def
//      here that specifies what attributes/ports it must expose.
//   3. Developer designs then provide concrete values for these specs.
// =============================================================================

// Import ScalarValues for primitive types (Real, Integer, Boolean, String).
private import ScalarValues::*;

// Package declaration — every SysML v2 file must have one.
package SpecsModel {

    // ---- Placeholder — replace with your specs ----

    // part def with body: Specifies what a part type must expose.
    // Example: part def ElectricMotor {
    //              port power : PowerPort;        // must have a power port
    //              attribute maxRPM : Real;       // must declare max RPM
    //              attribute maxRPM = 10000.0;    // default value
    //          }
    part def PlaceholderPart {
        // attribute: A typed property the part must expose.
        // Syntax: attribute <name> : <Type>;
        // The <Type> must be declared in system.sysml or be a primitive.
        attribute placeholderAttr : Real;
    }
}
