# Build the Revit 2026 add-in

The Windows ribbon entry point is `Ribbon.cs`. It opens the bundled Dynamo graph in Manual mode. The graph packages the geometry adapters, jurisdiction rules, markup and schedules under `prototype/`.

Use the .NET 8 SDK, Python 3.12 and the installed Autodesk Revit 2026 and Dynamo for Revit assemblies. From the repository root:

```powershell
py -3.12 -B -m unittest discover -s tests
py -3.12 -B prototype/package_visual_review.py
dotnet build add-in/AccessibilityReview.csproj -c Release
```

Pass `-p:RevitDir=<installation folder>` if Revit is installed elsewhere. For packaging, put the project DLL and the generated graph next to `Install.ps1` and the MIT license. The package resolves Autodesk and Dynamo dependencies from the host installation.

[User guide](../docs/USER_GUIDE.md) · [Revit add-in registration](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API/files/Revit_API_Revit_API_Developers_Guide/Introduction/Add_In_Integration/Revit_API_Revit_API_Developers_Guide_Introduction_Add_In_Integration_Add_in_Registration_html.html) · [DynamoRevit command source](https://github.com/DynamoDS/DynamoRevit/blob/master/src/DynamoRevit/DynamoRevit.cs)
