param([string]$BlenderExecutable = '')
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if ($BlenderExecutable) { $env:BLENDER_EXECUTABLE = (Resolve-Path -LiteralPath $BlenderExecutable).Path }
if ($env:BLENDER_EXECUTABLE) { $env:Path = (Split-Path $env:BLENDER_EXECUTABLE) + ';' + $env:Path }
$python = Join-Path $PSScriptRoot '.venv-visionsim\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Run setup_windows.ps1 first.' }
& $python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
exit $LASTEXITCODE
