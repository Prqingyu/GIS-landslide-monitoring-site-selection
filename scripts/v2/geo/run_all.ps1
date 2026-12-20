param(
    [string]$WorkRoot = 'C:\giswork\v2geo',
    [string]$ArcGisPython = 'C:\Python27\ArcGIS10.8\python.exe',
    [string]$Py3 = 'C:\Users\sango\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
)
# Re-run the complete geo-data pipeline for v2.
# Usage (from any directory):
#   powershell -ExecutionPolicy Bypass -File .\_work\v2\geo\scripts\run_all.ps1
$ErrorActionPreference = 'Stop'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
$geoDir = Split-Path $PSScriptRoot -Parent
$repoRoot = [IO.Path]::GetFullPath((Join-Path $geoDir '..\..\..'))

& (Join-Path $PSScriptRoot '00_download.ps1') -WorkRoot $WorkRoot
# PowerShell-internal calls do not set $LASTEXITCODE; rely on $ErrorActionPreference='Stop'.

& $ArcGisPython (Join-Path $PSScriptRoot '01_make_vectors_and_rasters.py')
if ($LASTEXITCODE -ne 0) { throw "01_make_vectors_and_rasters.py failed ($LASTEXITCODE)" }

& $ArcGisPython (Join-Path $PSScriptRoot '03_verify_arcpy.py')
if ($LASTEXITCODE -ne 0) { throw "03_verify_arcpy.py failed ($LASTEXITCODE)" }

# Publish the ArcGIS outputs (rasters, sidecars, fault shapefile, qa_arcpy.json)
Copy-Item -Path (Join-Path $WorkRoot 'out\*') -Destination $geoDir -Force -Recurse

& $Py3 (Join-Path $PSScriptRoot '02_stats_and_qa.py')
if ($LASTEXITCODE -ne 0) { throw "02_stats_and_qa.py failed ($LASTEXITCODE)" }

Write-Host "Pipeline finished. Outputs: $geoDir"
