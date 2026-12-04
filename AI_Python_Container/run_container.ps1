<#
.SYNOPSIS
  Starts the container from Windows (Docker runs inside WSL2).

.PARAMETER Terminal
  (-t) Open a shell inside the container afterwards.

.PARAMETER Check
  (-c) Run the GPU + GUI self-test inside the container.

.PARAMETER Distro
  WSL distribution that hosts Docker. Default: Ubuntu-24.04

.PARAMETER Usb
  Force trying the USB camera first (fallback: cast), regardless of history.

.PARAMETER Cast
  Force trying the Windows-camera cast first (fallback: USB), regardless of history.

  Without either flag: cast is tried first only if a previous cast session already
  saved working settings (camera\camcast_settings.json or ~\.camcast_settings.json) -
  i.e. casting worked here before. Otherwise USB is tried first (previous default).
#>
param(
    [Alias('t')]
    [switch]$Terminal,

    [Alias('c')]
    [switch]$Check,

    [string]$Distro = 'Ubuntu-24.04',

    [switch]$Usb,
    [switch]$Cast
)

if ($Usb -and $Cast) {
    Write-Error "Specify only one of -Usb / -Cast."
    exit 1
}

$winPath = $PSScriptRoot -replace '\\', '/'
$linuxPath = (wsl.exe -d $Distro -u root -- wslpath -u "$winPath" | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or -not $linuxPath) {
    Write-Error "Could not reach WSL distro '$Distro'. Check 'wsl -l -v' or pass -Distro <name>."
    exit 1
}
Write-Host "Workspace: $linuxPath"

$flags = @()
if ($Terminal) { $flags += '--terminal' }
if ($Check)    { $flags += '--check' }

wsl.exe -d $Distro -u root -- bash -lc "cd -- '$linuxPath' && bash ./run_container.sh $($flags -join ' ')"

# ----------------------------------------------------------
# SECTION TO ATTACH OR CAST A CAMERA TO THE DOCKER CONTAINER
# ----------------------------------------------------------

function Try-Usb {
    Write-Host "Trying to attach USB camera(s) (e.g. webcam) to the container."
    $usbScript = Join-Path $PSScriptRoot 'attach_wsl_usb_devices.ps1'
    if (-not (Test-Path $usbScript)) {
        Write-Warning "USB attach script not found at '$usbScript'."
        return 1
    }
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $usbScript
    return $LASTEXITCODE
}

function Try-Cast {
    # where the publisher launcher lives: <main>\camera or <container>\camera
    $castScript = Join-Path $PSScriptRoot 'camera\start_camera_publisher.ps1'
    if (-not (Test-Path $castScript)) {
        Write-Warning "Cast script not found at '$castScript'."
        return 1
    }
    $running = Get-CimInstance Win32_Process -Filter "Name LIKE 'python%'" |
        Where-Object { $_.CommandLine -match 'publisher_windows\.py' }
    if ($running) {
        Write-Host 'Camera cast is already running.'
        return 0
    }
    Write-Host "Starting camera cast ('camera\start_camera_publisher.ps1')..."
    Start-Process powershell.exe -WorkingDirectory (Split-Path $castScript) -ArgumentList @(
        '-NoProfile', '-ExecutionPolicy', 'Bypass', '-NoExit', '-File', "`"$castScript`"")
    Write-Host 'Camera cast started in a new window. Close that window to stop casting.'
    return 0
}

function Get-DefaultCameraOrder {
    # publisher_windows.py only writes this file after a cast session actually
    # delivered frames, so its presence means casting worked here before.
    $saved = @(
        (Join-Path $PSScriptRoot 'camera\camcast_settings.json'),
        (Join-Path $HOME '.camcast_settings.json')
    )
    if ($saved | Where-Object { Test-Path $_ }) { return 'cast' }
    return 'usb'
}

$first  = if ($Usb) { 'usb' } elseif ($Cast) { 'cast' } else { Get-DefaultCameraOrder }
$second = if ($first -eq 'usb') { 'cast' } else { 'usb' }
Write-Host "Camera: trying '$first' first (fallback: '$second')."

$camResult = if ($first -eq 'usb') { Try-Usb } else { Try-Cast }
if ($camResult -ne 0) {
    Write-Warning "Could not start the camera via '$first'; trying '$second'."
    $camResult = if ($second -eq 'usb') { Try-Usb } else { Try-Cast }
}
if ($camResult -ne 0) {
    Write-Error 'Could not attach a camera via USB or cast.'
    exit $camResult
}
exit 0
