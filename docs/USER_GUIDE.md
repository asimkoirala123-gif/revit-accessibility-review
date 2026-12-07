# Install and use Access Review

## Install on Windows

1. Close Revit. Download the [release ZIP for your Revit year](https://github.com/asimkoirala123-gif/revit-accessibility-review/releases/tag/v1.2.0) and extract it to a writable folder.
2. From PowerShell in the extracted folder, run `.\Install.ps1`. Keep the full `payload` folder next to the installer.
3. Start the matching Revit version. The installer registers a per-user `AccessibilityReview.addin` manifest and places the add-in under `%APPDATA%\Autodesk\Revit\Addins\<year>\AccessibilityReview`.
4. The DLL is unsigned. Revit can ask you whether to load it. Use the organization’s normal add-in review process. This add-in has no separate account or activation step.

Each package is compiled against the API for its Revit year. [Autodesk add-in registration](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API/files/Revit_API_Revit_API_Developers_Guide/Introduction/Add_In_Integration/Revit_API_Revit_API_Developers_Guide_Introduction_Add_In_Integration_Add_in_Registration_html.html)

## Run a review

1. Open a saved local RVT project. Choose **Add-Ins → Access Review → Access Review**.
2. Pick the jurisdiction, edition, building use and work type. Leave **Create red review views** checked to create the Revit plan, 3D and schedule outputs, or clear it to write external reports only.
3. Select **Run review**. Review required-access scope and applicable exceptions before relying on any result.
4. In the Project Browser, find the **UD Door Ramp** plan and 3D views, and **UD Accessibility Issues** in **Schedules/Quantities**. The schedule is a snapshot of that run. Recheck after editing the model.
5. Open the `visual-review-runs` folder beside the RVT for the JSON record, CSV findings and HTML and CSV issue schedules. Each result identifies the measurement and limit where available, the relevant source, and the affected elements.

The source repository also contains an optional `Accessibility_Visual_Review.dyn` graph for Dynamo with a compatible CPython 3 engine.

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

- **Ribbon button missing.** Restart Revit after installing. Confirm the manifest exists in the per-user add-in folder for that Revit year. If your version has **Add-Ins Manager**, check that Access Review is enabled.
- **Runtime files missing.** Re-extract the complete ZIP and reinstall with Revit closed.
- **Views or issue schedule missing.** Check the **Create red review views** setting, the run’s confirmed failure count, and `view_error` or `revit_issue_schedule_error` in the JSON report.
- **Uninstall.** Close Revit, remove the `AccessibilityReview.addin` manifest from the per-user add-in folder, and remove that package’s `AccessibilityReview` subfolder. The RVT keeps previously generated review views and schedules.
