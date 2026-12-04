# Windows launcher (no admin needed). Creates a venv next to this script on first run, then starts the publisher.
# Usage:
#   .\start_publisher.ps1                 # first run: arrow-key menus (camera, then mode). Next runs: reuses your saved choice
#   .\start_publisher.ps1 -Select         # show the menus again (they start on your saved choice)
#   .\start_publisher.ps1 -List           # print camera names
#   .\start_publisher.ps1 -ListOptions "<camera name>"   # print the camera's modes
#   .\start_publisher.ps1 -Diagnose        # also print FFmpeg's raw device/mode listing
#   .\start_publisher.ps1 -Camera "<name>" -Width 1280 -Height 720 -Fps 30   # force an MJPEG request, skips saved mode
param(
    [string]$Camera = "",
    [int]$Width = 0,
    [int]$Height = 0,
    [int]$Fps = 0,
    [switch]$Select,
    [switch]$List,
    [switch]$Diagnose,
    [string]$ListOptions = ""
)
$ErrorActionPreference = "Stop"
$venv = Join-Path $PSScriptRoot "camcast-venv"
if (-not (Test-Path "$venv\Scripts\python.exe")) {
    python -m venv $venv
    & "$venv\Scripts\python.exe" -m pip install --upgrade pip
    & "$venv\Scripts\python.exe" -m pip install av pyzmq numpy opencv-python
}
Set-Location $PSScriptRoot
$py = "$venv\Scripts\python.exe"
$dbg = @(); if ($Diagnose) { $dbg = @("--debug") }
if ($List)               { & $py publisher_windows.py --list @dbg; return }
if ($ListOptions -ne "") { & $py publisher_windows.py --list-options $ListOptions @dbg; return }
$pyArgs = @("publisher_windows.py") + $dbg
if ($Select)       { $pyArgs += "--select" }
if ($Camera -ne "") { $pyArgs += @("--camera", $Camera) }
if ($Width  -gt 0) { $pyArgs += @("--width",  $Width) }
if ($Height -gt 0) { $pyArgs += @("--height", $Height) }
if ($Fps    -gt 0) { $pyArgs += @("--fps",    $Fps) }
& $py @pyArgs