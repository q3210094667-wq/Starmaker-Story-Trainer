<#
.SYNOPSIS
  Build the standalone save editor (single .exe, no Python needed on the target PC).

.DESCRIPTION
  Wraps PyInstaller. The artwork bundle is optional: without -Assets the exe
  still runs, showing "?" portrait placeholders and solid-colour backgrounds.

.PARAMETER OutDir
  Where the exe is written. Default: <repo>\dist

.PARAMETER Assets
  Optional ui_assets.zip produced by tools\build_assets.py. Embedded as assets\ui_assets.zip.

.PARAMETER Icon
  Optional .ico for the exe.

.PARAMETER Onedir
  Build a folder instead of a single file (starts faster, easier to inspect).

.PARAMETER SkipDeps
  Do not run pip install (use when the environment is already prepared / offline).

.EXAMPLE
  .\build.ps1

.EXAMPLE
  .\build.ps1 -Assets ..\..\data\ui_assets.zip -Icon ..\..\assets\app.ico
#>
[CmdletBinding()]
param(
    [string]$OutDir = '',
    [string]$Assets = '',
    [string]$Icon = '',
    [switch]$Onedir,
    [switch]$SkipDeps,
    [string]$Python = '',
    [string]$Name = 'StarmakerSaveEditor'
)

$ErrorActionPreference = 'Stop'
function Fail($m) { Write-Host "[x] $m" -ForegroundColor Red; exit 1 }
function Info($m) { Write-Host "[*] $m" -ForegroundColor Cyan }
function Ok($m) { Write-Host "[+] $m" -ForegroundColor Green }

$here = $PSScriptRoot
$repo = Split-Path -Parent (Split-Path -Parent $here)
$script = Join-Path $here 'starmaker_save_editor.py'
if (-not (Test-Path -LiteralPath $script)) { Fail "Source not found: $script" }
if (-not $OutDir) { $OutDir = Join-Path $repo 'dist' }

# ---------- python ----------
# Prefer an interpreter that can actually import tkinter: some embedded /
# sandboxed Pythons ship without the Tcl/Tk data files and PyInstaller would
# silently build an exe without a GUI.
function Test-Tk($exe) {
    if (-not $exe) { return $false }
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        # Import alone is not enough: a broken Tcl/Tk install imports fine but
        # cannot create a window, and PyInstaller then drops the GUI silently.
        & $exe -c "import tkinter;r=tkinter.Tk();r.withdraw();r.update();r.destroy()" 2>$null | Out-Null
        return ($LASTEXITCODE -eq 0)
    } catch { return $false } finally { $ErrorActionPreference = $prev }
}
if (-not $Python) {
    $cands = @()
    if (Get-Command python -ErrorAction SilentlyContinue) { $cands += (Get-Command python).Source }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        try { $p312 = & py -3 -c "import sys;print(sys.executable)" 2>$null; if ($p312) { $cands += $p312 } } catch { }
    }
    $cands += @(
        "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe"
    )
    foreach ($c in $cands) {
        if ($c -and (Test-Path -LiteralPath $c) -and (Test-Tk $c)) { $Python = $c; break }
    }
    if (-not $Python) {
        Fail "No Python with tkinter found. Install the official CPython 3.9+ (python.org, 64-bit) with the 'tcl/tk' component, then run again or pass -Python <path>."
    }
}
try { $ver = & $Python -c "import sys;print('%d.%d.%d'%sys.version_info[:3])" } catch { Fail "Cannot run Python: $Python" }
Info "Python $ver"
$major, $minor = [int]($ver.Split('.')[0]), [int]($ver.Split('.')[1])
if ($major -lt 3 -or ($major -eq 3 -and $minor -lt 9)) { Fail "Python 3.9+ required, found $ver" }

if (-not $SkipDeps) {
    Info 'Installing dependencies (Pillow, PyInstaller)...'
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'   # pip writes progress to stderr; PS 5.1 would treat that as fatal
    & $Python -m pip install --disable-pip-version-check -q -r (Join-Path $here 'requirements.txt') -r (Join-Path $here 'requirements-build.txt')
    $pipRc = $LASTEXITCODE
    $ErrorActionPreference = $prev
    if ($pipRc -ne 0) { Fail 'pip install failed. Use -SkipDeps if the packages are already installed.' }
}

# ---------- pyinstaller args ----------
$pyiArgs = @(
    '-m', 'PyInstaller', '--noconfirm', '--clean',
    '--name', $Name,
    '--distpath', $OutDir,
    '--workpath', (Join-Path $repo 'build\save-editor'),
    '--specpath', (Join-Path $repo 'build')
)
if ($Onedir) { $pyiArgs += '--onedir' } else { $pyiArgs += '--onefile' }
$pyiArgs += '--windowed'

$keys = Join-Path $repo 'data\gallery_keys.gz'
if (Test-Path -LiteralPath $keys) {
    $pyiArgs += '--add-data'; $pyiArgs += "$keys;."
} else {
    Write-Host '[!] data\gallery_keys.gz missing - gallery unlock will fall back to the game folder / be limited.' -ForegroundColor Yellow
}
if ($Assets) {
    if (-not (Test-Path -LiteralPath $Assets)) { Fail "Assets not found: $Assets" }
    $pyiArgs += '--add-data'; $pyiArgs += "$Assets;assets"
    Info "Embedding artwork: $Assets"
} else {
    Info 'No -Assets: building without artwork (placeholder portraits, plain backgrounds).'
}
if ($Icon) {
    if (-not (Test-Path -LiteralPath $Icon)) { Fail "Icon not found: $Icon" }
    $pyiArgs += '--icon'; $pyiArgs += $Icon
}
$pyiArgs += $script

Info 'Running PyInstaller...'
$prev = $ErrorActionPreference
$ErrorActionPreference = 'Continue'   # PyInstaller logs to stderr; PS 5.1 would abort on the first line
$pyiOut = & $Python @pyiArgs 2>&1 | Tee-Object -Variable pyiLines
$pyiRc = $LASTEXITCODE
$ErrorActionPreference = $prev
$pyiOut | Out-Host
if ($pyiRc -ne 0) { Fail "PyInstaller failed with exit code $pyiRc" }
if (($pyiLines -join "`n") -match 'tkinter installation is broken') {
    Fail "This Python's tkinter is broken, so the exe would have no window. Install the official CPython with tcl/tk, or pass -Python <path-to-good-python>."
}

$exe = Join-Path $OutDir "$Name.exe"
if ($Onedir) { $exe = Join-Path $OutDir "$Name\$Name.exe" }
if (-not (Test-Path -LiteralPath $exe)) { Fail "Build finished but $exe was not produced." }
Ok "Built: $exe ($([math]::Round((Get-Item -LiteralPath $exe).Length / 1MB, 1)) MB)"
Write-Host '    Self-test:  & "' -NoNewline; Write-Host $exe -NoNewline; Write-Host '" --check'
