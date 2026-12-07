# Access Review for Revit

![Access Review logo](add-in/Assets/AccessReview.32.png)

Access Review screens door clear openings, ramp running slopes and designated circular turning spaces in Revit. It exports the findings and can create red plan and 3D review views and a Revit schedule of confirmed issues.

**[Download for Revit 2020–2026](https://github.com/asimkoirala123-gif/revit-accessibility-review/releases/tag/v1.2.0)** · [Install and run](docs/USER_GUIDE.md) · [Build from source](add-in/README.md)

## Quick start

1. Download the ZIP that matches your Revit year, extract it, and run `Install.ps1` in PowerShell with Revit closed.
2. Start Revit and open a saved local project. Choose **Add-Ins → Access Review → Access Review**.
3. Select a profile, building use and work type. Choose **Run review**. Enable **Create red review views** to generate Revit views and the issue schedule alongside the reports.

The installer is per Windows user. The add-in opens the review directly and bundles its Python runtime.

## Access Review screenshots

**Profile setup.** Choose the code profile, confirm the project scope and select the review outputs.

![Access Review profile setup with the Mobility Check logo and the 2010 ADA profile selected](docs/screenshots/profile-setup.png)

**Review results.** The dialog shows finding counts, screening score and verification coverage.

![Access Review results for the clinic benchmark with two failures and 0.8 percent verification coverage](docs/screenshots/review-results.png)

The two dialogs were captured from the packaged WPF interface in a standalone test host. The results use the recorded clinic benchmark from Revit 2026.3.

## Example reports

**Confirmed issues in the HTML schedule.** The excerpt shows the two verified failures from the clinic benchmark, with element IDs, limits and suggested corrections.

![Entrance clear opening and ramp slope failures in the exported HTML issue schedule](docs/screenshots/issue-schedule.png)

**Screening score and verification coverage.** This documentation view uses the recorded counts from the same Revit run. The score summarizes the two determinate checks. Coverage also accounts for the 249 rows with missing evidence.

![Screening summary showing two failures, 249 unresolved checks and 0.8 percent verification coverage](docs/screenshots/verification-coverage.png)

Example model credit — BSI (2020), “Medical-Dental Test Files,” buildingSMART International. The Revit working copy included a controlled entrance assembly. [Dataset and CC BY 4.0 attribution](https://github.com/buildingsmart-community/Community-Sample-Test-Files/blob/main/IFC%202.3.0.1%20%28IFC%202x3%29/Medical-Dental%20Clinic/README.md)

## Profile scope

Bundled references cover the DOJ 2010 ADA Standards, England’s non-domestic Approved Document M and a draft Kathmandu profile. Results apply to the measured conditions in the selected project scope. Use the guide to review unresolved evidence and profile imports.

[MIT license](LICENSE)
