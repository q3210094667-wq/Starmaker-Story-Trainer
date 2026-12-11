<#
.SYNOPSIS
  Local CI: the checks a pull request must pass before release.

.DESCRIPTION
  Runs on Windows with Python 3.9+ (tkinter required, because the data-table
  generator imports the editor module):

    1. python -m py_compile on every script
    2. Data.g.cs in sync with the Python character tables
    3. no game files / binaries tracked by git

  GitHub Actions is not used because pushing workflow files requires the
  `workflow` OAuth scope; run this script instead (or wire it into your own CI).

.EXAMPLE
  .\tools\ci.ps1
#>
[CmdletBinding()]
param([string]$Python = 'python')

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$fail = 0

function Step($name) { Write-Host "`n== $name ==" -ForegroundColor Cyan }

Step 'Python syntax'
$files = @(
    'src\save-editor\starmaker_save_editor.py',
    'tools\build_assets.py', 'tools\gen_char_data.py',
    'tools\check_data_sync.py', 'tools\dump_chars.py'
)
foreach ($f in $files) {
    & $Python -m py_compile (Join-Path $repo $f)
    if ($LASTEXITCODE -ne 0) { Write-Host "[x] $f" -ForegroundColor Red; $fail = 1 } else { Write-Host "[+] $f" }
}

Step 'Data tables in sync'
& $Python (Join-Path $repo 'tools\check_data_sync.py')
if ($LASTEXITCODE -ne 0) { $fail = 1 }

Step 'No game files or binaries tracked'
Push-Location $repo
try {
    $tracked = git ls-files
    $bad = $tracked | Select-String -Pattern '(^|/)(Starmaker Story\.exe|portraits\.(dat|json)|ui_assets\.zip|NANOSAVE_[0-9]+|BepInEx/)|\.(dll|exe)$'
    if ($bad) { Write-Host "[x] forbidden files tracked:" -ForegroundColor Red; $bad; $fail = 1 }
    else { Write-Host "[+] clean ($($tracked.Count) files)" }
} finally { Pop-Location }

if ($fail) { Write-Host "`nCI FAILED" -ForegroundColor Red; exit 1 }
Write-Host "`nCI PASSED" -ForegroundColor Green
