Set-Location -Path $PSScriptRoot
$DatasetsRoot = "..\PythonProjects\datasets\label-studio\data\files"
New-Item -ItemType Directory -Force -Path $DatasetsRoot | Out-Null

Write-Host "Starting Label Studio (offline)..." -ForegroundColor Cyan
docker compose up -d

$LsUrl = "http://localhost:9089"
$AdminUser = "admin@local.test"   # must match compose.yaml LABEL_STUDIO_USERNAME
$AdminPass = "admin1234"          # must match compose.yaml LABEL_STUDIO_PASSWORD

Write-Host "Waiting for Label Studio to start..." -ForegroundColor Cyan
$ready = $false
for ($i = 0; $i -lt 60; $i++) {
    try {
        Invoke-WebRequest -Uri "$LsUrl/user/login/" -UseBasicParsing -TimeoutSec 3 | Out-Null
        $ready = $true
        break
    } catch { Start-Sleep -Seconds 2 }
}

if ($ready) {
    try {
        Write-Host "Configuring API access token automatically..." -ForegroundColor Cyan

        $loginPage = Invoke-WebRequest -Uri "$LsUrl/user/login/" -SessionVariable ws -UseBasicParsing
        $csrf = ($ws.Cookies.GetCookies($LsUrl) | Where-Object { $_.Name -eq "csrftoken" }).Value

        Invoke-WebRequest -Uri "$LsUrl/user/login/" -Method Post -WebSession $ws -UseBasicParsing `
            -Headers @{ Referer = "$LsUrl/user/login/" } `
            -Body @{ email = $AdminUser; password = $AdminPass; csrfmiddlewaretoken = $csrf } | Out-Null

        $csrf2 = ($ws.Cookies.GetCookies($LsUrl) | Where-Object { $_.Name -eq "csrftoken" }).Value

        Invoke-RestMethod -Uri "$LsUrl/api/jwt/settings" -Method Post -WebSession $ws `
            -Headers @{ "X-CSRFToken" = $csrf2 } -ContentType "application/json" `
            -Body (@{ legacy_api_tokens_enabled = $true; api_token_ttl_days = 365 } | ConvertTo-Json) | Out-Null

        $tokenResp = Invoke-RestMethod -Uri "$LsUrl/api/current-user/token" -WebSession $ws `
            -Headers @{ "X-CSRFToken" = $csrf2 }
        $token = if ($tokenResp.token) { $tokenResp.token } else { $tokenResp.Token }

        if ($token) {
            Set-Content -Path ".\.env" -Value "LABEL_STUDIO_API_KEY=$token"
            Write-Host "API token configured automatically." -ForegroundColor Green
            Write-Host "Applying it to the ML backend containers..." -ForegroundColor Cyan
            docker compose up -d | Out-Null
        } else {
            throw "Token not returned"
        }
    } catch {
        Write-Host "Could not auto-configure the API token. Fallback: Account & Settings > Access Token" -ForegroundColor Yellow
        Write-Host "  (enable Legacy Token in Organization > API Tokens Settings if missing), then put it in .env" -ForegroundColor Yellow
    }
} else {
    Write-Host "Label Studio didn't respond in time - skipping auto token setup." -ForegroundColor Yellow
}

Write-Host "Opening browser..." -ForegroundColor Cyan
Start-Process "$LsUrl"

Write-Host ""
Write-Host "Login: admin@local.test / admin1234" -ForegroundColor Green
Write-Host "Put images to label in: $DatasetsRoot" -ForegroundColor Yellow
Write-Host "To stop: run stop-label-studio.ps1" -ForegroundColor Yellow
