<#
.SYNOPSIS
  Build everything this machine is able to build.

.DESCRIPTION
  * Save editor: always, if a Python with tkinter is available.
  * Live plugin: only when -GameDir points at a real install.
  * Artwork: only when -ArtDir is given (runs tools\build_assets.py first).

.EXAMPLE
  .\build-all.ps1 -GameDir "D:\Games\PC"

.EXAMPLE
  .\build-all.ps1 -GameDir "D:\Games\PC" -ArtDir "D:\my-art"
#>
[CmdletBinding()]
param(
    [string]$GameDir = '',
    [string]$ArtDir = '',
    [string]$OutDir = '',
    [switch]$SkipDeps,
    [switch]$Onedir
)

$ErrorActionPreference = 'Stop'
$repo = $PSScriptRoot
if (-not $OutDir) { $OutDir = Join-Path $repo 'dist' }

$portraits = ''
$assets = ''

if ($ArtDir) {
    Write-Host '[*] Building artwork bundles...' -ForegroundColor Cyan
    & python (Join-Path $repo 'tools\build_assets.py') --assets $ArtDir --out (Join-Path $repo 'data')
    if ($LASTEXITCODE -ne 0) { Write-Host '[x] build_assets.py failed' -ForegroundColor Red; exit 1 }
    $portraits = Join-Path $repo 'data\portraits.dat'
    $assets = Join-Path $repo 'data\ui_assets.zip'
} elseif ((Test-Path (Join-Path $repo 'data\portraits.dat')) -and (Test-Path (Join-Path $repo 'data\ui_assets.zip'))) {
    $portraits = Join-Path $repo 'data\portraits.dat'
    $assets = Join-Path $repo 'data\ui_assets.zip'
    Write-Host '[*] Using existing artwork in data\' -ForegroundColor Cyan
} else {
    Write-Host '[!] No artwork: both builds will use placeholders.' -ForegroundColor Yellow
}

Write-Host '[*] Building save editor...' -ForegroundColor Cyan
$seArgs = @{ OutDir = (Join-Path $OutDir 'editor') }
if ($assets) { $seArgs.Assets = $assets }
if ($SkipDeps) { $seArgs.SkipDeps = $true }
if ($Onedir) { $seArgs.Onedir = $true }
& (Join-Path $repo 'src\save-editor\build.ps1') @seArgs
if ($LASTEXITCODE -ne 0) { exit 1 }

if ($GameDir) {
    Write-Host '[*] Building live plugin...' -ForegroundColor Cyan
    $plArgs = @{ GameDir = $GameDir; OutDir = (Join-Path $OutDir 'plugin') }
    if ($portraits) { $plArgs.Portraits = $portraits }
    & (Join-Path $repo 'src\live-plugin\build.ps1') @plArgs
    if ($LASTEXITCODE -ne 0) { exit 1 }
} else {
    Write-Host '[i] -GameDir not given: skipped the plugin (needs the game assemblies).' -ForegroundColor DarkGray
}

Write-Host ''
Write-Host "[+] Done. Output: $OutDir" -ForegroundColor Green
