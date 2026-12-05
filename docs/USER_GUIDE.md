# Install and use Accessibility Review

## Install on Windows

1. Close all Revit instances. Download and extract [AccessibilityReview-Revit2026.zip](../dist/AccessibilityReview-Revit2026.zip?raw=true) to a writable folder.
2. From PowerShell in that folder, run `.\Install.ps1`. Keep the DLL and Dynamo graph next to the installer script while running it.
3. Start Revit 2026. The installer registers a per-user `AccessibilityReview.addin` manifest and places the DLL and graph under `%APPDATA%\Autodesk\Revit\Addins\2026\AccessibilityReview`.
4. The DLL is unsigned. Revit can ask you whether to load it. Use the organization’s normal add-in review process. This add-in has no separate account or activation step.

The build was compiled against Revit 2026.3 and its installed Dynamo for Revit assemblies. The DLL, packaged graph, installer syntax and pure rule tests were checked. Compatibility with other Revit point releases and the installed ribbon button still need live verification. [Autodesk add-in registration](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API/files/Revit_API_Revit_API_Developers_Guide/Introduction/Add_In_Integration/Revit_API_Revit_API_Developers_Guide_Introduction_Add_In_Integration_Add_in_Registration_html.html)

## Run a review

1. Open a saved local RVT project. Choose **Add-Ins → Accessibility Review → Check Accessibility**. The button opens the bundled Dynamo graph in **Manual** mode.
2. Select **Create red review views** and press **Run** to create the Revit plan, 3D and schedule outputs. Choose **False** to write external reports alone.
3. Pick the jurisdiction, edition, building use and work type, then select **Run review**. Review required-access scope and applicable exceptions before relying on any result.
4. In the Project Browser, find the **UD Door Ramp** plan and 3D views, and **UD Accessibility Issues** in **Schedules/Quantities**. The schedule is a snapshot of that run. Recheck after editing the model.
5. Open the `visual-review-runs` folder beside the RVT for the JSON record, CSV findings and HTML and CSV issue schedules. Each result identifies the measurement and limit where available, the relevant source, and the affected elements.

You can also open `Accessibility_Visual_Review.dyn` directly through **Manage → Dynamo** and run it in Manual mode.

## Interpret the four outcomes

| Outcome | Meaning |
| --- | --- |
| Pass | The measured condition meets the selected threshold, within its stated evidence interval. |
| Fail | The evidence establishes that the selected threshold is missed. Red review views identify the issue or its host-view witness. |
| Unable to verify | Scope, geometry, an exception, or measurement precision needs more evidence. |
| Not applicable | The documented scope excludes the condition. |

The screening score is passes divided by determinate checks. Verification coverage is determinate checks divided by applicable or potentially applicable checks. Read the two together. For Revit links, use plan witnesses and element identifiers in the report where the checker cannot apply an individual 3D override.

## Evidence and profiles

- **Door clear opening.** The native adapter needs confirmed open-leaf pose and the limiting leaf/stop geometry. A nominal family width alone cannot establish clear width.
- **Ramp running slope.** The adapter needs a supported, uniform ramp walking face with horizontal going and vertical rise. Landings, handrails and cross slope need their own evidence.
- **Circular turning space.** The documented benchmark measures its modeled turning pocket. The ADA also permits a T-shaped alternative, which this check leaves for separate review.
- **Custom profiles.** Copy the [example JSON](../prototype/jurisdictions/profile-import-examples.v1.json) into an `AccessibilityProfiles` folder next to the RVT. Use a unique ID and retain the units and evaluator semantics of the basis profile. Add the local source, edition, clause, applicability and exceptions. Imported profiles are Draft and appear in the selector. Import errors are reported with the run.

[Profile source data](../prototype/jurisdictions/profiles.v1.json) · [DOJ 2010 ADA Standards](https://www.ada.gov/law-and-regs/design-standards/2010-stds/)

## If the button or outputs are missing

- **Ribbon button missing.** Restart Revit after installing. Confirm the manifest exists in the Revit 2026 per-user add-in folder and the add-in is enabled in **Add-Ins Manager**.
- **Graph missing.** Re-extract the complete ZIP and reinstall with Revit closed.
- **Views or issue schedule missing.** Check the **Create red review views** setting, the run’s confirmed failure count, and `view_error` or `revit_issue_schedule_error` in the JSON report.
- **Uninstall.** Close Revit, remove the `AccessibilityReview.addin` manifest from the per-user add-in folder, and remove that package’s `AccessibilityReview` subfolder. The RVT keeps previously generated review views and schedules.
