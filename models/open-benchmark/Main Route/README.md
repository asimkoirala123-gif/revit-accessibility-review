# Clinic main-route development benchmark

The source depicts an east-facing pair of glazed doors that opens into Central Waiting (space 1AC1). The two source door representations share one geometric opening at approximately X 0.287 m, Y 31.695 m in the IFC world frame. The authoring graph looks up that opening and two nearby interior doorways in the imported Revit document, preserves the original files, and creates two derivatives. It removes the previous exterior mock-up from the derivatives. It models opened leaves and jamb/stop solids at the selected openings, a ramp and landings at the east approach, and opposed fixed seating along the circular turning pocket. The derivatives are development geometry. The prescribed access route and the applicability facts are scenario inputs.

| Check | Before design target | After design target | ADA comparison |
| --- | ---: | ---: | ---: |
| Main entrance clear opening | 740 mm | 1060 mm | 812.8 mm minimum |
| Patient administration door | 740 mm | 930 mm | 812.8 mm minimum |
| Reception consultation door | 710 mm | 920 mm | 812.8 mm minimum |
| Ramp running slope, 150 mm rise | 13.33% | 6.67% | 1:12 maximum |
| Circular turning diameter | 1180 mm | 1700 mm | 60 in (1524 mm exact) minimum |

## Reproduce and verify

1. Rebuild the main graph with `py -3.12 -B prototype/package_visual_review.py`, then run `py -3.12 -B prototype/package_clinic_route.py`.
2. In Revit 2026, open the saved `Clinic_Entrance_Baseline.rvt` produced by the existing clinic-pair workflow. Open `Prepare_Clinic_Main_Route.dyn` from the generated Main Route folder in Dynamo and run it in Manual mode. It creates Before and After RVTs beside the source, uses the same checking code as the main graph, asserts all five development outcomes, and exports plan and full-floor images.
3. Verify the source-door mapping, leaf-to-stop widths, rise and horizontal going, and circular footprint independently in dimensioned Revit views. Confirm the ramp deck meets the approach and threshold, with no new cross-route interference. Review the whole-route coverage and qualitative features separately. The target dimensions here predate the live run.

The selected circular alternative is a design assumption. Where a T-shaped turning solution might be used and the circular check is too small, the checker asks for more evidence. Bounding intervals in the tagged study describe its rectangular modeled pocket. Other projects need a verified floor boundary, surveyed fixed obstructions and permitted knee/toe clearances. A passing running slope does not establish ramp width, cross slope, edge protection, drainage, landings or maneuvering clearance. The ramp study uses a 150 mm test rise rather than assuming site survey elevations.

The model comes from BSI (2020), “Medical-Dental Test Files,” buildingSMART International, CC BY 4.0. The clinic entrance assembly, two nearby doors, and fixed furnishings are adapted for this study. [Original dataset](https://github.com/buildingsmart-community/Community-Sample-Test-Files/blob/main/IFC%202.3.0.1%20%28IFC%202x3%29/Medical-Dental%20Clinic/README.md)

## Research basis

- DOJ §404.2.3 and its figure establish the open-leaf-to-stop witness and require a greater clear width at deep openings. Door swing, projections, latch-side maneuvering space and the required active leaf need specific evidence. [2010 ADA Standards](https://www.ada.gov/law-and-regs/design-standards/2010-stds/) [U.S. Access Board door guide](https://www.access-board.gov/ada/guides/chapter-4-entrances-doors-and-gates/)
- DOJ §405.2 governs running slope. The analysis uses the rise and horizontal projection of the flight, preserving the distinction between running and cross slope. The existing-facility exception requires space-constraint evidence. [U.S. Access Board ramp guide](https://www.access-board.gov/ada/guides/chapter-4-ramps-and-curb-ramps/)
- DOJ §304.3 allows circular and T-shaped alternatives. The test uses the circular alternative, with modeled boundaries and furniture. [US Access Board turning space guide](https://www.access-board.gov/files/ada/guides/clear-floor-space.pdf)
- The Solihin and Eastman rule classification distinguishes direct attribute checks from checks that require derived geometry. The project retains measured geometry and scoping evidence with the verdict so the rule can be audited without rerunning Revit. [Research paper](https://doi.org/10.1016/j.autcon.2015.01.003)

The reopened IFC derivatives were also measured offline with IfcOpenShell. The shared rule engine classified the five development conditions as Fail in the before copy and Pass in the after copy. [Measured IFC evidence](IFC-Geometry-Verification.json). Native Revit import, visual review and ribbon smoke testing remain separate from this evidence.
