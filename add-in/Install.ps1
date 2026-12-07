[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$payload = Join-Path $PSScriptRoot 'payload'
$dll = Join-Path $payload 'AccessReview.Revit.dll'
$yearFile = Join-Path $PSScriptRoot 'RevitYear.txt'
if (!(Test-Path -LiteralPath $dll) -or !(Test-Path -LiteralPath $yearFile) -or
    !(Test-Path -LiteralPath (Join-Path $payload 'lib/encodings/__init__.py'))) {
    throw 'Extract the complete ZIP before running Install.ps1.'
}

$year = (Get-Content -Raw -LiteralPath $yearFile).Trim()
if ($year -notmatch '^202[0-6]$') {
    throw "Invalid Revit year in this package. $year"
}
$version = [System.Reflection.AssemblyName]::GetAssemblyName($dll).Version.ToString(3)
$stamp = (Get-FileHash -LiteralPath $dll).Hash.Substring(0, 12).ToLowerInvariant()
$addinDir = Join-Path $env:APPDATA "Autodesk/Revit/Addins/$year"
$root = Join-Path $addinDir 'AccessibilityReview'
$target = Join-Path $root "$version-$stamp"
$manifest = Join-Path $addinDir 'AccessibilityReview.addin'
$token = [guid]::NewGuid().ToString('N')
$pending = Join-Path $addinDir "AccessibilityReview-$token.tmp"
$stage = Join-Path $root ".$token"
$assembly = [System.Security.SecurityElement]::Escape((Join-Path $target 'AccessReview.Revit.dll'))
$registration = @"
<?xml version="1.0" encoding="utf-8"?>
<RevitAddIns>
  <AddIn Type="Application">
    <Name>AccessAbility</Name>
    <Assembly>$assembly</Assembly>
    <AddInId>4AEF8B84-FB44-40FA-8F34-B6533485066D</AddInId>
    <FullClassName>AccessibilityReview.Ribbon</FullClassName>
    <VendorId>AKUD</VendorId>
    <VendorDescription>AccessAbility</VendorDescription>
  </AddIn>
</RevitAddIns>
"@

New-Item -ItemType Directory -Force -Path $root | Out-Null
try {
    if (!(Test-Path -LiteralPath $target)) {
        Copy-Item -LiteralPath $payload -Destination $stage -Recurse
        try {
            [System.IO.Directory]::Move($stage, $target)
        } catch [System.IO.IOException] {
            if (!(Test-Path -LiteralPath $target -PathType Container)) { throw }
        }
    }
    foreach ($file in Get-ChildItem -LiteralPath $payload -File -Recurse) {
        $installed = Join-Path $target ($file.FullName.Substring($payload.Length + 1))
        if (!(Test-Path -LiteralPath $installed -PathType Leaf) -or
            (Get-FileHash -LiteralPath $file.FullName).Hash -ne (Get-FileHash -LiteralPath $installed).Hash) {
            throw "The installed version differs from this package. $installed"
        }
    }
    [System.IO.File]::WriteAllText($pending, $registration)
    if ([System.IO.File]::Exists($manifest)) {
        [System.IO.File]::Replace($pending, $manifest, ($manifest + '.bak'))
    } else {
        try {
            [System.IO.File]::Move($pending, $manifest)
        } catch [System.IO.IOException] {
            if (![System.IO.File]::Exists($manifest)) { throw }
            [System.IO.File]::Replace($pending, $manifest, ($manifest + '.bak'))
        }
    }
} finally {
    if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
    if (Test-Path -LiteralPath $pending) { Remove-Item -LiteralPath $pending -Force }
}
Write-Output "AccessAbility $version installed for this Windows user. Start or restart Revit $year and open Add-Ins."
