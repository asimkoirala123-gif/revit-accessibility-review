# Revit Accessibility Review

Research prototype for screening door clear openings, ramp running slope, and a documented circular turning-space layout. The Revit 2026 ribbon command opens the bundled Dynamo graph in Manual mode. After selecting the jurisdiction and project settings, the graph can write an issue schedule, red plan and full-floor review views, and evidence exports.

- [Compiled Revit 2026 package](dist/AccessibilityReview-Revit2026.zip)
- [Installation and source build instructions](add-in/README.md)
- [Clinic case and rule references](models/open-benchmark/Main%20Route/README.md)
- [Manual Dynamo graph](prototype/Accessibility_Visual_Review.dyn)

The bundled jurisdiction selector includes U.S. DOJ ADA 2010, England's non-domestic Approved Document M, and a draft Kathmandu profile. The circular turning check is scoped to the tagged clinic case and the ADA circular alternative. Ambiguous or unsupported evidence remains unresolved. An ADA comparison result is not a certification of a whole building.

Compile target: .NET 8 on Revit 2026. The compile and pure rule tests have been run. End-to-end testing of the ribbon installer and the revised RVT generation remains pending. The package is unsigned and requires the user's existing Autodesk Revit and bundled Dynamo installation.

Run the automated checks from the repository root with `py -3.12 -B -m unittest discover -s tests`. The clinic dataset is available from buildingSMART under CC BY 4.0. Third-party RVT files, personal portfolio files, and Autodesk assemblies are not distributed in this source repository.
