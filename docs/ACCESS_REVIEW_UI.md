# Access Review design and verification

## Interface decisions

Access Review has one setup screen and one results screen. Setup gives the building use and work type the same prominence as the jurisdiction. The selected profile shows its edition, status and applicability before the reviewer runs. An imported profile is identified as a draft. A search covers jurisdiction, edition and profile ID. Reload reads the local JSON again and displays import diagnostics. The last jurisdiction, building use and work type are kept locally per saved RVT path.

The review can write the report alone or also create the red Revit views and issue schedule. The results show all four states in words. Screening score and verification coverage appear together, and the reviewer can copy the summary or open the actual report and output folder.

## Accessibility design

- Version 1.2 uses the Mobility Check logo in the dialogs and at 32 px and 16 px in the ribbon. The smaller embedded icon serves the Quick Access Toolbar. [Autodesk ribbon API guidance](https://help.autodesk.com/cloudhelp/2025/ENU/Revit-API/files/Revit_API_Developers_Guide/Introduction/Add_In_Integration/Revit_API_Revit_API_Developers_Guide_Introduction_Add_In_Integration_Ribbon_Panels_and_Controls_html.html)
- The WPF forms use named native controls, visible keyboard focus, access keys, predictable Tab order, Enter to run, Escape to close, and a scrolling body. High Contrast uses the Windows system palette when a dialog opens. The selected theme and text are independent of red and green geometry markup. [Microsoft Windows accessibility checklist](https://learn.microsoft.com/en-us/windows/apps/design/accessibility/accessibility-checklist)
- Calculated normal-theme contrast is 13.49:1 for primary text, 7.20:1 for secondary text on the main background, 6.64:1 for secondary text in the profile card, and 7.84:1 for the primary button. These are sampled color pairs. Validate control states and interaction in the real host. [WCAG contrast and use of color](https://www.w3.org/TR/WCAG22/)
- For users who need assistive technology, verify names and roles using Accessibility Insights or Inspect. Have keyboard-only and Narrator users complete the same tasks. Cover profile import errors, empty searches, error recovery, report viewing and cancellation. Repeat in Windows High Contrast and at 125%, 150% and 200% scaling. [Microsoft accessibility testing](https://learn.microsoft.com/en-us/windows/uwp/accessibility/accessibility-testing)

## Code profiles and evidence

The evaluator supports the semantics of the three bundled bases. A project can add a compatible local profile and preserve its source, edition, clause, units, applicability and exceptions. A jurisdiction with a different measurement method or branching rule needs its own evaluator and independently labeled fixtures. In the UI, give every imported variant a recognizable jurisdiction and edition. Keep scope and interpretation gaps visible in the findings.

The toilet graphic uses a horizontal floor-plane view. A solid circle is the measured turning footprint and the dashed circle shows the selected 1,524 mm ADA reference diameter. The reviewed example uses a circular turning space. An alternate T-shaped layout and knee or toe space require separate evidence. [U.S. Access Board turning space guidance](https://www.access-board.gov/ada/guides/chapter-6-toilet-rooms/)

## Distribution and adoption

Version 1.2 installs per Windows user. The package includes the runtime and the ribbon opens the review directly. The add-in has no account or activation step. See the release for build and runtime validation status. [Autodesk add-in registration](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API/files/Revit_API_Developers_Guide/Introduction/Add_In_Integration/Revit_API_Revit_API_Developers_Guide_Introduction_Add_In_Integration_Add_in_Registration_html.html)

Independent evidence should include a recorded task run by an accessibility reviewer, the UI Automation names and focus order, and fixture measurements that were set before the add-in ran. Record time to locate an issue, successful keyboard completion, recovery from an invalid profile, and any mismatch between report, schedule and geometry. Test multiple Revit releases in clean sessions before adding them to the supported list.

## Live validation record for version 1.1

Revit 2026.3.0.37 loaded Access Review 1.1 from the registered per-user installation folder using a session manifest. The older add-in was already in that session. The session manifest uses a separate registration ID and points to the actual installed 1.1 DLL. A clean-start registration still needs verification because the previous fresh Revit process stopped at Autodesk License Manager.

The live 2010 ADA run reproduced the two expected test-bay failures, a 780 mm door opening against 812.8 mm and a 13.33% ramp against 8.33%. It created the red plan, full-floor 3D view and issue schedule. Results recorded 249 unable to verify and 0.8% coverage. Keyboard search and Tab focus, profile reload with zero import errors, and copying the results summary were observed in the live dialogs. A full Narrator and High Contrast usability session is pending.

The original after diagram reported the radius between tagged test obstructions. A Revit solid intersection at the plotted center found about 98 mm² of wall overlap with the required circle at 5–25 mm above floor level. The sheet now labels the 820 mm radius as a test-pocket measurement and calls out the wall overlap. The check does not establish whether an alternate center fits.
