# Revit 2026 add-in

The add-in adds **Check Accessibility** to Revit's **Add-Ins** ribbon. It opens the same bundled Dynamo graph in Manual mode so the reviewer can inspect the inputs and press Run. Select the project profile and confirm the scope. The graph writes plan and full-floor 3D review views, a Revit schedule snapshot, and JSON, CSV and HTML reports beside the project. Run the graph directly from Manage > Dynamo for the same checks.

## Build and install

Use the .NET 8 SDK and the installed Autodesk Revit 2026 API and Dynamo for Revit assemblies. From the repository root run:

```powershell
py -3.12 -B prototype/package_visual_review.py
dotnet build add-in/AccessibilityReview.csproj -c Release
```

Pass `-p:RevitDir=<installation folder>` if Revit is installed elsewhere. Place `Install.ps1` next to `AccessibilityReview.dll` and `Accessibility_Visual_Review.dyn` from the output folder, then run the script with Revit closed. It registers the add-in under the current Windows user's Revit 2026 add-in directory. Downloaded packages may prompt for trust through Revit. The add-in has no separate account or activation service. Revit and its bundled Dynamo are host requirements.

The package distributes the project DLL and graph only. Autodesk libraries are resolved from the user's installation. This is a research prototype for screening specific measured conditions. Project scoping, source interpretation and uncertain geometry need discipline review.

References: [Revit add-in registration](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API/files/Revit_API_Developers_Guide/Introduction/Add_In_Integration/Revit_API_Revit_API_Developers_Guide_Introduction_Add_In_Integration_Add_in_Registration_html.html), [DynamoRevit command and journal keys](https://github.com/DynamoDS/DynamoRevit/blob/master/src/DynamoRevit/DynamoRevit.cs), [2010 ADA Standards](https://www.ada.gov/law-and-regs/design-standards/2010-stds/).
