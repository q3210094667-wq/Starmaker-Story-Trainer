<#
.SYNOPSIS
  Build the Starmaker Story live trainer plugin (BepInEx 5 / Mono).

.DESCRIPTION
  Compiles LiveTrainer.cs + Data.g.cs against the assemblies shipped with the
  game and writes StarmakerLiveTrainer.dll.

  The game itself, its assemblies and any extracted artwork are NOT part of this
  repository. You must own a copy of the game and point -GameDir at it.

.PARAMETER GameDir
  Folder that contains "Starmaker Story.exe".

.PARAMETER OutDir
  Where the DLL is written. Default: .\dist

.PARAMETER Portraits
  Optional path to a portraits.dat produced by tools\build_assets.py.
  Without it the DLL is built without embedded portraits and the panel shows
  initial-letter placeholders instead of character art. Everything else works.

.PARAMETER Install
  Copy the built DLL into <GameDir>\BepInEx\plugins.

.PARAMETER Csc
  Explicit path to Roslyn csc.exe. Auto-detected when omitted.

.EXAMPLE
  .\build.ps1 -GameDir "D:\Games\Starmaker Story" -Install

.EXAMPLE
  .\build.ps1 -GameDir "D:\Games\Starmaker Story" -Portraits ..\..\data\portraits.dat -OutDir .\dist
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$GameDir,
    [string]$OutDir = (Join-Path $PSScriptRoot 'dist'),
    [string]$Portraits = '',
    [switch]$Install,
    [string]$Csc = ''
)

$ErrorActionPreference = 'Stop'
function Fail($msg) { Write-Host "[x] $msg" -ForegroundColor Red; exit 1 }
function Info($msg) { Write-Host "[*] $msg" -ForegroundColor Cyan }
function Ok($msg) { Write-Host "[+] $msg" -ForegroundColor Green }

# ---------- 1. sanity checks -------------------------------------------------
if (-not (Test-Path -LiteralPath $GameDir)) { Fail "GameDir not found: $GameDir" }
$exe = Join-Path $GameDir 'Starmaker Story.exe'
if (-not (Test-Path -LiteralPath $exe)) { Fail "Starmaker Story.exe not found in $GameDir" }

$managed = Join-Path $GameDir 'Starmaker Story_Data\Managed'
if (-not (Test-Path -LiteralPath $managed)) { Fail "Managed folder not found: $managed" }

$core = Join-Path $GameDir 'BepInEx\core'
if (-not (Test-Path -LiteralPath $core)) {
    Fail "BepInEx not found under $GameDir. Install BepInEx 5.4.x (x64, Mono) first - see docs/INSTALL.md."
}

$refs = @(
    'mscorlib.dll', 'netstandard.dll', 'System.dll', 'System.Core.dll',
    'UnityEngine.CoreModule.dll', 'UnityEngine.dll', 'UnityEngine.IMGUIModule.dll',
    'UnityEngine.InputLegacyModule.dll', 'UnityEngine.TextRenderingModule.dll',
    'UnityEngine.ImageConversionModule.dll', 'GameCreator.Runtime.Core.dll'
)
foreach ($r in $refs) {
    if (-not (Test-Path -LiteralPath (Join-Path $managed $r))) { Fail "Missing assembly: $managed\$r" }
}
$bepinexDll = Join-Path $core 'BepInEx.dll'
if (-not (Test-Path -LiteralPath $bepinexDll)) { Fail "Missing assembly: $bepinexDll" }

# ---------- 2. locate Roslyn csc --------------------------------------------
if (-not $Csc) {
    $candidates = @(
        "$env:ProgramFiles\Microsoft Visual Studio\2022\BuildTools\MSBuild\Current\Bin\Roslyn\csc.exe",
        "$env:ProgramFiles\Microsoft Visual Studio\2022\Community\MSBuild\Current\Bin\Roslyn\csc.exe",
        "$env:ProgramFiles\Microsoft Visual Studio\2022\Professional\MSBuild\Current\Bin\Roslyn\csc.exe",
        "$env:ProgramFiles\Microsoft Visual Studio\2022\Enterprise\MSBuild\Current\Bin\Roslyn\csc.exe",
        "${env:ProgramFiles(x86)}\Microsoft Visual Studio\2022\BuildTools\MSBuild\Current\Bin\Roslyn\csc.exe"
    )
    $vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
    if (Test-Path -LiteralPath $vswhere) {
        $found = & $vswhere -latest -products * -requires Microsoft.Component.MSBuild -find 'MSBuild\**\Bin\Roslyn\csc.exe' 2>$null
        if ($found) { $candidates = @($found) + $candidates }
    }
    foreach ($c in $candidates) {
        if ($c -and (Test-Path -LiteralPath $c)) { $Csc = $c; break }
    }
}
if (-not $Csc -or -not (Test-Path -LiteralPath $Csc)) {
    Fail "Roslyn csc.exe not found. Install 'Visual Studio 2022 Build Tools' with the .NET desktop workload, or pass -Csc <path>."
}
Info "csc: $Csc"

# ---------- 3. compile -------------------------------------------------------
if (-not (Test-Path -LiteralPath $OutDir)) { New-Item -ItemType Directory -Force -Path $OutDir | Out-Null }
$out = Join-Path $OutDir 'StarmakerLiveTrainer.dll'
if (Test-Path -LiteralPath $out) { Remove-Item -LiteralPath $out -Force }

$cscArgs = @(
    '/nologo', '/target:library', '/nostdlib+', '/langversion:9', '/optimize+',
    "/out:$out"
)
if ($Portraits) {
    if (-not (Test-Path -LiteralPath $Portraits)) { Fail "Portraits resource not found: $Portraits" }
    $cscArgs += "/resource:$Portraits,StarmakerLive.portraits.dat"
    Info "Embedding portraits: $Portraits"
} else {
    Info 'No -Portraits given: building without artwork (letter placeholders will be shown).'
}
foreach ($r in $refs) { $cscArgs += "/r:$(Join-Path $managed $r)" }
$cscArgs += "/r:$bepinexDll"
$cscArgs += (Join-Path $PSScriptRoot 'LiveTrainer.cs')
$cscArgs += (Join-Path $PSScriptRoot 'Data.g.cs')

$prevEap = $ErrorActionPreference
$ErrorActionPreference = 'Continue'   # csc may write to stderr; PS 5.1 treats that as fatal
& $Csc @cscArgs 2>&1 | ForEach-Object { if ($_ -is [System.Management.Automation.ErrorRecord]) { $_.ToString() } else { $_ } }
$cscRc = $LASTEXITCODE
$ErrorActionPreference = $prevEap
if ($cscRc -ne 0) { Fail "csc failed with exit code $cscRc" }
Ok "Built: $out ($((Get-Item -LiteralPath $out).Length) bytes)"

# ---------- 4. optional install ---------------------------------------------
if ($Install) {
    $plugins = Join-Path $GameDir 'BepInEx\plugins'
    if (-not (Test-Path -LiteralPath $plugins)) { New-Item -ItemType Directory -Force -Path $plugins | Out-Null }
    Copy-Item -LiteralPath $out -Destination (Join-Path $plugins 'StarmakerLiveTrainer.dll') -Force
    Ok "Installed to: $plugins\StarmakerLiveTrainer.dll"
    Write-Host '    Start the game, the panel opens automatically (F8 toggles).' -ForegroundColor DarkGray
}

