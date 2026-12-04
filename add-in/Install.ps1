[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
if (Get-Process Revit -ErrorAction SilentlyContinue) {
    throw 'Close Revit before replacing the add-in files.'
}
$dll = Join-Path $PSScriptRoot 'AccessibilityReview.dll'
$graph = Join-Path $PSScriptRoot 'Accessibility_Visual_Review.dyn'
if (!(Test-Path -LiteralPath $dll) -or !(Test-Path -LiteralPath $graph)) {
    throw 'Extract the whole package before running Install.ps1.'
}
$addinDir = Join-Path $env:APPDATA 'Autodesk/Revit/Addins/2026'
$target = Join-Path $addinDir 'AccessibilityReview'
New-Item -ItemType Directory -Force -Path $target | Out-Null
Copy-Item -LiteralPath $dll, $graph -Destination $target -Force
$assembly = [System.Security.SecurityElement]::Escape((Join-Path $target 'AccessibilityReview.dll'))
@"
<?xml version="1.0" encoding="utf-8"?>
<RevitAddIns>
  <AddIn Type="Application">
    <Name>Accessibility Review</Name>
    <Assembly>$assembly</Assembly>
    <AddInId>4AEF8B84-FB44-40FA-8F34-B6533485066D</AddInId>
    <FullClassName>AccessibilityReview.Ribbon</FullClassName>
    <VendorId>AKUD</VendorId>
    <VendorDescription>Accessibility Review</VendorDescription>
  </AddIn>
</RevitAddIns>
"@ | Set-Content -LiteralPath (Join-Path $addinDir 'AccessibilityReview.addin') -Encoding utf8
Write-Output 'Installed for this Windows user. Start Revit 2026 and open Add-Ins.'
