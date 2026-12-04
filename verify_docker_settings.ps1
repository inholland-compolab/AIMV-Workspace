Write-Host ""
Write-Host "Checking WSL2..." -ForegroundColor Cyan

$distros = @(
    wsl.exe --list --quiet |
        ForEach-Object {
            $name = [string]$_
            $name = $name -replace "`0", ""
            $name = $name -replace "[^\P{C}]", ""
            $name.Trim()
        } |
        Where-Object { $_ }
)

$distroFound = $distros.Count -gt 0

if ($distroFound) {
    Write-Host "WSL2 enabled" -ForegroundColor Green
}
else {
    Write-Host "WSL2 NOT enabled" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "Checking Docker WSL Integration..." -ForegroundColor Cyan

$settingsFile = Join-Path $env:APPDATA "Docker\settings-store.json"

if (-not (Test-Path $settingsFile)) {
    Write-Host "Docker Desktop settings file not found." -ForegroundColor Red
    exit 2
}

try {
    $settings = Get-Content $settingsFile -Raw | ConvertFrom-Json
}
catch {
    Write-Host "Unable to read Docker Desktop settings." -ForegroundColor Red
    exit 2
}

$defaultDistro = $null

try {
    $defaultDistro = (
        wsl.exe --status |
        Select-String "Default Distribution"
    ).ToString().Split(":")[1].Trim()
}
catch {
}

$integrationEnabled = $false

if ($settings.EnableIntegrationWithDefaultWslDistro -and
    $defaultDistro -eq "Ubuntu-24.04") {
    $integrationEnabled = $true
}

if ($settings.IntegratedWslDistros -contains "Ubuntu-24.04") {
    $integrationEnabled = $true
}

if (-not $integrationEnabled) {
    Write-Host "WSL integration: DISABLED" -ForegroundColor Red
    Write-Host "Ubuntu-24.04 is not enabled in Docker Desktop."

    Write-Host ""
    Write-Host "Enable it in:" -ForegroundColor Yellow
    Write-Host "Docker Desktop -> Settings -> Resources -> WSL Integration"

    exit 3
}

Write-Host "WSL integration: ENABLED (configuration)" -ForegroundColor Green

Write-Host ""
Write-Host "Verifying Docker access from Ubuntu-24.04..." -ForegroundColor Cyan

$output = (
    wsl.exe -d Ubuntu-24.04 -- docker info 2>&1 |
    Out-String
).Trim()

$exitCode = $LASTEXITCODE

if ($exitCode -eq 0) {
    Write-Host "Docker access: OK" -ForegroundColor Green
    Write-Host "Docker Desktop integration is working."
    exit 0
}

if ($output -match "Cannot connect to the Docker daemon") {
    Write-Host "Docker access: FAILED" -ForegroundColor Yellow
    Write-Host "Docker Desktop integration exists, but Docker Desktop is not running."
    Write-Host ""
    Write-Host $output
    exit 4
}

if ($output -match "docker.*could not be found") {
    Write-Host "Docker access: FAILED" -ForegroundColor Red
    Write-Host "Integration appears configured, but Docker is unavailable in Ubuntu-24.04."
    Write-Host ""
    Write-Host $output
    exit 5
}

Write-Host $output
Write-Host ""
Write-Host "Docker integration state: UNKNOWN" -ForegroundColor Red
exit 6