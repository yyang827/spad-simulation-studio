param([string]$BlenderExecutable = '')
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Check-Exit { if ($LASTEXITCODE -ne 0) { throw "Command failed (exit $LASTEXITCODE)" } }
if (-not $BlenderExecutable) { $BlenderExecutable = $env:BLENDER_EXECUTABLE }
if (-not $BlenderExecutable) { $b = Get-Command blender -ErrorAction SilentlyContinue; if ($b) { $BlenderExecutable = $b.Source } }
if (-not $BlenderExecutable -or -not (Test-Path -LiteralPath $BlenderExecutable -PathType Leaf)) { throw 'Install Blender and add it to PATH, or supply -BlenderExecutable with its full executable path.' }
$BlenderExecutable = (Resolve-Path -LiteralPath $BlenderExecutable).Path
$env:Path = (Split-Path $BlenderExecutable) + ';' + $env:Path
$env:BLENDER_EXECUTABLE = $BlenderExecutable
& $BlenderExecutable --version; Check-Exit
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { Write-Warning 'FFmpeg not found. Some video features may not work.' }
py -3.12 --version; Check-Exit
$venv = Join-Path $PSScriptRoot '.venv-visionsim'
$python = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path $python)) { py -3.12 -m venv $venv; Check-Exit }
& $python -c "import sys; assert sys.version_info[:2] == (3,12), sys.version"; Check-Exit
& $python -m pip install --upgrade pip; Check-Exit
& $python -m pip install -r requirements.txt; Check-Exit
$vs = Join-Path $venv 'Scripts\visionsim.exe'
& $vs post-install; Check-Exit
& $vs --help; Check-Exit
Write-Host 'Setup complete. Run run_windows.ps1 with the same Blender path if needed.'
