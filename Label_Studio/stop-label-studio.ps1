Set-Location -Path $PSScriptRoot
docker compose down
Write-Host "Label Studio stopped." -ForegroundColor Cyan
