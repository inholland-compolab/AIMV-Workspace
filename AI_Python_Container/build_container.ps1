<#
.SYNOPSIS
  Builds and starts the container from Windows. Docker runs inside WSL2; all
  logic lives in build_container.sh, this script only hands over to it.

.PARAMETER Backend
  auto (default) | nvidia | amd | cpu

.PARAMETER Distro
  WSL distribution that hosts Docker. Default: Ubuntu-24.04
#>
param(
    [ValidateSet('auto', 'nvidia', 'amd', 'cpu')]
    [string]$Backend,

    [string]$Distro = 'Ubuntu-24.04'
)

# Prompt if not specified
while (-not $Backend) {
	$Backend = Read-Host "Select backend (auto, nvidia, amd, cpu)"

	if ($Backend -notin @('auto', 'nvidia', 'amd', 'cpu')) {
		Write-Host "Invalid option. Choose: auto, nvidia, amd, cpu" -ForegroundColor Red
		$Backend = $null
		}
}

$winPath = $PSScriptRoot -replace '\\', '/'
$linuxPath = (wsl.exe -d $Distro -u root -- wslpath -u "$winPath" | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or -not $linuxPath) {
    Write-Error "Could not reach WSL distro '$Distro'. Check 'wsl -l -v' or pass -Distro <name>."
    exit 1
}
Write-Host "Workspace: $linuxPath"

# Informational only - the actual backend detection happens inside WSL.
$gpus = @(Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name })
if ($gpus) { Write-Host ("Windows sees: " + ($gpus -join ', ')) }
if ($Backend -eq 'auto' -and ($gpus -match 'Radeon|AMD') -and -not ($gpus -match 'NVIDIA')) {
    Write-Host "Note: AMD GPU acceleration is not available for this container on Windows" -ForegroundColor Yellow
    Write-Host "      (ROCm needs native Linux). The CPU backend will be used." -ForegroundColor Yellow
}

wsl.exe -d $Distro -u root -- bash -lc "cd -- '$linuxPath' && bash ./build_container.sh --backend $Backend"
exit $LASTEXITCODE
