# Build AccessAbility for Revit 2020–2026

Use the .NET 8 SDK and Python 3.12 on Windows. Each build needs the matching Autodesk Revit API assemblies, `RevitAPI.dll` and `RevitAPIUI.dll`. The project defaults to the installed Revit directory. For a build machine with standalone references, put each year's API assemblies and any required companion references in a folder named after the year.

| Revit | Add-in target |
| --- | --- |
| 2020 | .NET Framework 4.7.2 |
| 2021, 2022, 2023, 2024 | .NET Framework 4.8 |
| 2025, 2026 | .NET 8 for Windows |

From the repository root:

```powershell
py -3.12 -B -m unittest discover -s tests
.\add-in\Build-Packages.ps1
```

Pass `-RevitYear 2024,2026` to select years or `-RevitReferenceRoot C:\RevitReferences` to use an alternate root. Packages appear in `dist/packages`.

To build a single year without making a ZIP:

```powershell
dotnet build add-in/AccessibilityReview.csproj -c Release -p:RevitYear=2026
```

Pass `-p:RevitDir=<reference folder>` when building against a different path. Each build checks the reference assemblies' major versions. The ZIP includes the embedded review runner, the Python runtime and its notices. Revit supplies its own API assemblies at run time.

The optional Dynamo graph uses the same review source. Regenerate it with `py -3.12 -B prototype/package_visual_review.py`.

[User guide](../docs/USER_GUIDE.md) · [Autodesk Revit SDKs](https://aps.autodesk.com/developer/overview/revit-api) · [Autodesk .NET migration guide](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API/files/Revit_API_Developers_Guide/Introduction/Getting_Started/Using_the_Autodesk_Revit_API/Revit_API_Revit_API_Developers_Guide_Introduction_Getting_Started_Using_the_Autodesk_Revit_API_NET8_Update_html.html)
