$ErrorActionPreference = "Stop"

$usbipd = Get-Command usbipd.exe -ErrorAction SilentlyContinue

if (-not $usbipd) {
    $usbipdPath = "C:\Program Files\usbipd-win\usbipd.exe"
    if (-not (Test-Path $usbipdPath)) {
        Write-Warning "usbipd-win is not installed. It is required to enable webcam/camera passthrough to the Docker environment. Install it with: winget install --exact dorssel.usbipd-win"

        $install = Read-Host "Install now? (Y/N)"

        if ($install -match '^[Yy]$') {
            winget install --exact dorssel.usbipd-win --accept-package-agreements --accept-source-agreements
        } else {
            throw "Cannot continue without usbipd-win."
        }
    }
} else {

    $usbipdPath = $usbipd.Source

}

$usbLines = @(& $usbipdPath list)
$cameraLines = $usbLines | Where-Object {
    $_ -match '^\s*(\d+-\d+(?:\.\d+)*)\s+\S+\s+.*(camera|webcam|imaging|video)'
}
$busIds = @($cameraLines | ForEach-Object {
    if ($_ -match '^\s*(\d+-\d+(?:\.\d+)*)\s+') {
        $Matches[1]
    }
} | Select-Object -Unique)

if (-not $busIds) {
    Write-Host 'No USB camera devices were found in usbipd.'
    exit 0
}

$usbStatus = $usbLines -join [Environment]::NewLine
$pendingBusIds = @($busIds | Where-Object {
    $busId = [regex]::Escape($_)
    $usbStatus -notmatch "(?m)^\s*$busId\s+.*Attached\s*$"
})
if (-not $pendingBusIds) {
    Write-Host "USB camera bus IDs $($busIds -join ', ') are already attached to WSL2."
    exit 0
}

$isAdministrator = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)

if (-not $isAdministrator) {
    $process = Start-Process -FilePath "powershell.exe" -Verb RunAs -Wait -PassThru -ArgumentList @(
        "-NoProfile",
        "-ExecutionPolicy", "Bypass",
        "-File", $PSCommandPath
    )
    exit $process.ExitCode
}

foreach ($busId in $pendingBusIds) {
    $escapedBusId = [regex]::Escape($busId)
    if ($usbStatus -match "(?m)^\s*$escapedBusId\s+.*Attached\s*$") {
        Write-Host "USB bus ID $busId is already attached; skipping."
        continue
    }

    & $usbipdPath bind --busid $busId
    if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne 1) {
        throw "Could not share USB bus ID $busId."
    }

    & $usbipdPath attach --wsl --busid $busId
    if ($LASTEXITCODE -ne 0) {
        throw "Could not attach USB bus ID $busId to WSL2."
    }
}

& $usbipdPath list
