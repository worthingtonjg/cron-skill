param(
    [string]$DestinationRoot = $env:CODEX_HOME,
    [switch]$Force
)

$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$source = Join-Path $repoRoot ".codex\skills\nutrition-tracker"

if (-not $DestinationRoot) {
    $DestinationRoot = Join-Path $env:USERPROFILE ".codex"
}

$destination = Join-Path $DestinationRoot "skills\nutrition-tracker"

if ((Test-Path $destination) -and -not $Force) {
    Write-Host "Nutrition tracker skill is already installed at $destination"
    Write-Host "Use -Force to reinstall from the repo copy."
    exit 0
}

New-Item -ItemType Directory -Force -Path $destination | Out-Null
Copy-Item -Path (Join-Path $source "*") -Destination $destination -Recurse -Force

Write-Host "Installed nutrition-tracker skill to $destination"
