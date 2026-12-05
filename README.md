# Revit Accessibility Review

A Revit 2026 add-in that opens a Dynamo review for door clear openings and ramp running slopes. It creates red plan and full-floor 3D review views and a Revit schedule of confirmed issues. A circular turning-space check is included for the documented ADA benchmark geometry.

**[Download the Revit 2026 add-in ZIP](dist/AccessibilityReview-Revit2026.zip?raw=true)** · [Install and run](docs/USER_GUIDE.md) · [Build from source](add-in/README.md)

## Quick start

1. Extract the ZIP, close Revit and run the included `Install.ps1` in PowerShell.
2. Open a saved local project in Revit 2026 and choose **Add-Ins → Accessibility Review → Check Accessibility**.
3. Press **Run** in Dynamo, then select the jurisdiction, edition, building use and work type. Leave **Create red review views** on to generate views and the in-model schedule.

The supplied package was compiled against the installed Revit 2026.3 API and uses Dynamo for Revit. The ribbon installer still needs a live smoke test. The examples below come from a completed Dynamo run in Revit 2026.3.

## Output screenshots

**Confirmed issues in the HTML schedule.** The excerpt shows the two verified failures from the clinic benchmark, with element IDs, limits and suggested corrections.

![Entrance clear opening and ramp slope failures in the exported HTML issue schedule](docs/screenshots/issue-schedule.png)

**Screening score and verification coverage.** This documentation view uses the recorded counts from the same Revit run. The score summarizes the two determinate checks. Coverage also accounts for the 249 rows with missing evidence.

![Screening summary showing two failures, 249 unresolved checks and 0.8 percent verification coverage](docs/screenshots/verification-coverage.png)

Example model credit — BSI (2020), “Medical-Dental Test Files,” buildingSMART International. The Revit working copy included a controlled entrance assembly. [Dataset and CC BY 4.0 attribution](https://github.com/buildingsmart-community/Community-Sample-Test-Files/blob/main/IFC%202.3.0.1%20%28IFC%202x3%29/Medical-Dental%20Clinic/README.md)

## Profile scope

Bundled references cover the DOJ 2010 ADA Standards, England’s non-domestic Approved Document M and a draft Kathmandu profile. Results apply to the measured conditions in the selected project scope. Use the guide to review unresolved evidence and profile imports.

[MIT license](LICENSE)
