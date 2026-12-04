<#
.SYNOPSIS
    Fresh-environment repair for the PythonProject container - run it from Windows.

.DESCRIPTION
    Runs scripts\env_fix.sh inside the Linux environment, which fixes the two
    things that break on every fresh container / rebuilt venv:

      1) Pylance cannot resolve "from tensorflow.keras.datasets import cifar10"
         because TF >= 2.16 creates tf.keras at runtime and ships no
         site-packages/tensorflow/keras folder. The script recreates it as a
         symlink to keras/_tf_keras/keras (what Python itself loads).

      2) WSLg loses a KeyRelease now and then, so the X server believes a key is
         held down and floods the focused window with ~25 auto-repeat presses per
         second. With 'q' stuck, cv2.waitKey(0) returns 113 instantly and imshow
         windows vanish before painting. The script synthesises the missing
         KeyReleases via XTEST.

    The environment is reached through Docker Desktop (docker exec) or WSL.

.PARAMETER Check
    Report only - change nothing (exit code 1 when something is broken).
.PARAMETER Keras / Keys
    Apply only fix 1) or only fix 2).
.PARAMETER Wait
    Seconds to wait for the venv/tensorflow to appear before fixing (the image
    installs packages on first start). Use -Wait 900 right after a fresh start.
.PARAMETER Target
    Auto (default), Docker or Wsl. Auto prefers docker exec when docker exists.
.PARAMETER Container
    Container name/id. When empty, running containers are matched by
    -ContainerPattern; if that is ambiguous the candidates are listed.
.PARAMETER RemotePath
    Path of the project inside Linux (default /workspace/PythonProject).
.PARAMETER RestartWsl
    Nuclear option for stuck keys when X cannot be reached: 'wsl --shutdown'.
    This stops every WSL instance and any VS Code server - confirm first, or
    add -Force.
.PARAMETER DryRun
    Print the command that would be executed and exit.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\scripts\env-fix.ps1 -Wait 900
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\scripts\env-fix.ps1 -Check
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\scripts\env-fix.ps1 -Container my-cpu-box -Keras
#>
[CmdletBinding()]
param(
    [switch]$Check,
    [switch]$Keras,
    [switch]$Keys,
    [ValidateSet('Auto','Docker','Wsl')][string]$Target = 'Auto',
    [string]$Container = '',
    [string]$ContainerPattern = 'pythonproject|python-project|cv|cpu',
    [string]$RemotePath = '/workspace/PythonProject',
    [string]$Distro = '',
    [int]$Wait = 0,
    [switch]$RestartWsl,
    [switch]$Force,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

function Write-Step {
    param([string]$Message, [string]$ForegroundColor = 'Gray')
    Write-Host "[env-fix] $Message" -ForegroundColor $ForegroundColor
}
function Fail([string]$m)       { Write-Host "[env-fix] ERROR: $m" -ForegroundColor Red; exit 2 }

# ---------------------------------------------------------------- WSL restart
if ($RestartWsl) {
    Write-Step "'wsl --shutdown' clears ALL WSLg state, including stuck keys."
    Write-Step 'Every running WSL instance, dev container and VS Code server is stopped.'
    if (-not $Force -and -not $DryRun) {
        $answer = Read-Host 'Continue? [y/N]'
        if ($answer -notmatch '^(y|yes)$') { Write-Step 'aborted'; exit 0 }
    }
    if ($DryRun) { Write-Step 'would run: wsl.exe --shutdown'; exit 0 }
    & wsl.exe --shutdown
    if ($LASTEXITCODE -ne 0) { Fail "wsl --shutdown failed (exit $LASTEXITCODE)" }
    Write-Step 'WSL stopped. Start it again (docker compose up -d / Docker Desktop), then run:'
    Write-Step '  powershell -ExecutionPolicy Bypass -File .\scripts\env-fix.ps1 -Wait 900'
    exit 0
}

# ------------------------------------------------------------- bash argument
$remoteScript = "$RemotePath/scripts/env_fix.sh"
$bashArgs = @($remoteScript)
if ($Check)      { $bashArgs += '--check' }
if ($Keras)      { $bashArgs += '--keras' }
if ($Keys)       { $bashArgs += '--keys' }
if ($Wait -gt 0) { $bashArgs += @('--wait', "$Wait") }

$dockerCmd = $null
foreach ($name in 'docker.exe','docker') {
    $c = Get-Command $name -ErrorAction SilentlyContinue
    if ($c) { $dockerCmd = $c.Source; break }
}

$resolvedTarget = $Target
if ($resolvedTarget -eq 'Auto') {
    if ($dockerCmd) { $resolvedTarget = 'Docker' } elseif (Get-Command wsl.exe -ErrorAction SilentlyContinue) { $resolvedTarget = 'Wsl' }
    elseif ($DryRun) { $resolvedTarget = 'Docker'; Write-Step 'note: neither docker nor wsl.exe found (dry run assumes Docker)' }
    else { Fail 'neither docker nor wsl.exe was found on this machine' }
}

$exe = $null; $preArgs = @()
if ($resolvedTarget -eq 'Docker') {
    if (-not $dockerCmd) {
        if (-not $DryRun) { Fail 'docker not found (install Docker Desktop or use -Target Wsl)' }
        $dockerCmd = 'docker'
    }
    if (-not $Container -and $dockerCmd -and -not $DryRun) {
        $running = @(& $dockerCmd ps --format '{{.Names}}' 2>$null)
        if ($LASTEXITCODE -ne 0) { Fail "'docker ps' failed - is Docker Desktop running?" }
        $cands = @($running | Where-Object { $_ -match $ContainerPattern })
        if ($cands.Count -eq 0 -and $running.Count -eq 1) { $cands = $running }
        if ($cands.Count -eq 0) { Fail "no running container matches '$ContainerPattern' (running: $($running -join ', ')) - pass -Container <name>"
        } elseif ($cands.Count -gt 1) { Fail "several containers match '$ContainerPattern' ($($cands -join ', ')) - pass -Container <name>" }
        $Container = $cands[0]
    }
    if (-not $Container) { $Container = '<container>' }
    $exe = $dockerCmd
    $preArgs = @('exec', $Container, 'bash')
} else {
    if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue) -and -not $DryRun) {
        Fail 'wsl.exe not found (use -Target Docker)'
    }
    $exe = 'wsl.exe'
    $preArgs = @()
    if ($Distro)      { $preArgs += @('-d', $Distro) }
    $preArgs += @('--cd', $RemotePath, '--', 'bash')
}

Write-Step "transport : $resolvedTarget$(if ($Container) { " container '$Container'" })"
Write-Step "command   : $exe $($preArgs -join ' ') $($bashArgs -join ' ')"
if ($DryRun) { Write-Step 'dry run - nothing executed'; exit 0 }

# ---------------------------------------------------------------- execute it
& $exe @preArgs @bashArgs
$code = $LASTEXITCODE
Write-Host ''
if ($code -eq 0) {
    if ($Check) { Write-Step 'check passed: environment is already good' -ForegroundColor Green }
    else        { Write-Step 'fixes applied' -ForegroundColor Green }
    Write-Step "VS Code: Ctrl+Shift+P -> 'Python: Restart Language Server' (or Reload Window)"
} elseif ($code -eq 1) {
    Write-Step 'something is still broken - see the FAIL lines above' -ForegroundColor Yellow
} else {
    Write-Step "remote script exited with code $code" -ForegroundColor Red
}
exit $code
