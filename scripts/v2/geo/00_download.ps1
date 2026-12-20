param(
    [string]$WorkRoot = 'C:\giswork\v2geo'
)
# 00_download.ps1 - reproducible download of gmt-china china-geospatial-data v0.4.0
# (geo3al.gmt + CN-faults.gmt), SHA256 check, extraction, and staging of units.tif.
$ErrorActionPreference = 'Stop'
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch {}

$geoDir = Split-Path $PSScriptRoot -Parent
$repoRoot = [IO.Path]::GetFullPath((Join-Path $geoDir '..\..\..'))
$url = 'https://github.com/gmt-china/china-geospatial-data/releases/download/v0.4.0/china-geospatial-data-UTF8.zip'
$expected = '4262a3348c32b36af06a6dcf7d86eeb339b5a5ed58564d16dd14892182b958f6'

foreach ($d in @('downloads', 'extract\geo3al_v040', 'work', 'out', 'tmp')) {
    New-Item -ItemType Directory -Force -Path (Join-Path $WorkRoot $d) | Out-Null
}

$zip = Join-Path $WorkRoot 'downloads\china-geospatial-data-UTF8_v0.4.0.zip'
$need = $true
if (Test-Path $zip) {
    $h = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
    if ($h -eq $expected) { $need = $false }
    else { Write-Host "Existing zip hash mismatch; re-downloading." }
}
if ($need) {
    Write-Host "Downloading $url"
    Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing -TimeoutSec 600
    $h = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
    if ($h -ne $expected) { throw "SHA256 mismatch: $h (expected $expected)" }
}
Write-Host "zip SHA256 OK: $expected"

$gmt = Join-Path $WorkRoot 'extract\geo3al_v040\china-geospatial-data-UTF8\geo3al.gmt'
if (-not (Test-Path $gmt)) {
    Expand-Archive -Path $zip -DestinationPath (Join-Path $WorkRoot 'extract\geo3al_v040') -Force
}
if (-not (Test-Path $gmt)) { throw "geo3al.gmt not found after extraction: $gmt" }
Write-Host "GMT files ready: $(Split-Path $gmt -Parent)"

$units = Join-Path $repoRoot 'data\work\rasters\units.tif'
if (-not (Test-Path $units)) { throw "units.tif not found: $units" }
Copy-Item -Path $units -Destination (Join-Path $WorkRoot 'work\units.tif') -Force
$unitsTfw = Join-Path $repoRoot 'data\work\rasters\units.tfw'
if (Test-Path $unitsTfw) {
    Copy-Item -Path $unitsTfw -Destination (Join-Path $WorkRoot 'work\units.tfw') -Force
}
Write-Host "Staged units.tif to $(Join-Path $WorkRoot 'work\units.tif')"

# Optional provenance snapshot (USGS FGDC metadata for geo3al).
$src = Join-Path $geoDir 'source'
New-Item -ItemType Directory -Force -Path $src | Out-Null
$xml = Join-Path $src 'usgs_geo3al_fgdc_metadata.xml'
if (-not (Test-Path $xml)) {
    try {
        Invoke-WebRequest -Uri 'https://data.usgs.gov/datacatalog/metadata/USGS.60abc7f9d34ea221ce51e5ee.xml' -OutFile $xml -UseBasicParsing -TimeoutSec 90
    } catch {
        Write-Host "WARNING: could not fetch USGS metadata snapshot: $($_.Exception.Message)"
    }
}
Write-Host "Download/staging complete."
