[CmdletBinding()]
param(
    [ValidateSet(2020, 2021, 2022, 2023, 2024, 2025, 2026)]
    [int[]]$RevitYear = (2020..2026),
    [string]$RevitReferenceRoot,
    [string]$Dotnet = 'dotnet',
    [string]$Destination = (Join-Path $PSScriptRoot '../dist/packages')
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$project = Join-Path $PSScriptRoot 'AccessibilityReview.csproj'
$destinationDir = New-Item -ItemType Directory -Force -Path $Destination
$stagingRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("AccessAbility-build-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $stagingRoot | Out-Null

try {
    foreach ($year in $RevitYear) {
        $build = @('build', $project, '-c', 'Release', "-p:RevitYear=$year",
            '-v:minimal', '-warnAsMessage:MSB3277')
        if ($RevitReferenceRoot) {
            $referenceDir = Join-Path $RevitReferenceRoot $year
            if (Test-Path -LiteralPath $referenceDir -PathType Container) {
                $build += "-p:RevitDir=$referenceDir"
            }
        }
        & $Dotnet @build
        if ($LASTEXITCODE -ne 0) { throw "Revit $year build failed." }

        $framework = switch ($year) {
            2020 { 'net472'; break }
            { $_ -le 2024 } { 'net48'; break }
            default { 'net8.0-windows' }
        }
        $output = Join-Path $PSScriptRoot "bin/Release/Revit$year/$framework"
        $dll = Join-Path $output 'AccessReview.Revit.dll'
        $version = [System.Reflection.AssemblyName]::GetAssemblyName($dll).Version.ToString(3)
        $stage = New-Item -ItemType Directory -Path (Join-Path $stagingRoot $year)
        $payload = New-Item -ItemType Directory -Path (Join-Path $stage.FullName 'payload')
        $files = Get-ChildItem -LiteralPath $output -File | Where-Object {
            $_.Extension -eq '.dll' -or $_.Name -eq 'AccessReview.Revit.deps.json'
        }
        if ($files.Name -match '^RevitAPI') { throw "The Revit $year output includes Autodesk assemblies." }
        foreach ($file in $files) { Copy-Item -LiteralPath $file.FullName -Destination $payload.FullName }
        foreach ($directory in 'lib', 'licenses') {
            Copy-Item -LiteralPath (Join-Path $output $directory) -Destination $payload.FullName -Recurse
        }
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Install.ps1') -Destination $stage.FullName
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot '../LICENSE') -Destination (Join-Path $stage.FullName 'LICENSE.txt')
        Set-Content -LiteralPath (Join-Path $stage.FullName 'RevitYear.txt') -Value $year -Encoding ascii
        $name = "AccessAbility-Revit$year-v$version.zip"
        $archive = Join-Path $stagingRoot $name
        [System.IO.Compression.ZipFile]::CreateFromDirectory($stage.FullName, $archive)
        Move-Item -LiteralPath $archive -Destination (Join-Path $destinationDir.FullName $name) -Force
        Write-Output "Packaged $name"
    }
} finally {
    Remove-Item -LiteralPath $stagingRoot -Recurse -Force
}
