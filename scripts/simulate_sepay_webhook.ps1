<#
.SYNOPSIS
  Gui 1 webhook SePay gia lap (ky HMAC dung) toi backend dang chay o localhost:8000,
  de test luong dong bo ngan hang ma khong can chuyen khoan that.

.PARAMETER Amount
  So tien (VND), mac dinh 20000.

.PARAMETER Content
  Noi dung chuyen khoan, mac dinh "Test mo phong".

.PARAMETER Type
  "out" (tien ra / chi) hoac "in" (tien vao / thu). Mac dinh "out".

.PARAMETER BankAccountXid
  sepay_bank_account_id cua tai khoan da lien ket trong FinMate. Mac dinh la tai khoan
  da lien ket trong qua trinh phat trien - doi lai neu ban lien ket tai khoan khac.

.PARAMETER Accumulated
  So du ngan hang bao ve sau giao dich nay. 0 = mo phong "ngan hang khong ho tro so du"
  (balance_source se thanh estimated). Mac dinh 0.

.EXAMPLE
  .\scripts\simulate_sepay_webhook.ps1
  .\scripts\simulate_sepay_webhook.ps1 -Amount 50000 -Content "Tien nuoc thang 8" -Accumulated 1900000
  .\scripts\simulate_sepay_webhook.ps1 -Type in -Amount 2000000 -Content "Luong thang 8"
#>
param(
    [int]$Amount = 20000,
    [string]$Content = "Test mo phong",
    [ValidateSet("out", "in")]
    [string]$Type = "out",
    [string]$BankAccountXid = "3236e103-9844-11f1-b21a-a6006ab65aca",
    [int]$Accumulated = 0,
    [string]$BackendUrl = "http://localhost:8000"
)

$envFile = Join-Path $PSScriptRoot "..\.env"
$secret = (Get-Content $envFile | Where-Object { $_ -match "^SEPAY_WEBHOOK_SECRET=" }) -replace "^SEPAY_WEBHOOK_SECRET=", ""
if (-not $secret) {
    Write-Error "Khong tim thay SEPAY_WEBHOOK_SECRET trong .env"
    exit 1
}

$externalId = "SIM-" + [guid]::NewGuid().ToString("N").Substring(0, 12)
$payload = [ordered]@{
    id               = $externalId
    gateway          = "TPBank"
    transactionDate  = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    accountNumber    = "0000000000000"
    bank_account_xid = $BankAccountXid
    content          = $Content
    transferType     = $Type
    transferAmount   = $Amount
    accumulated      = $Accumulated
    referenceCode    = "SIM-REF-" + (Get-Random -Maximum 999999)
}
$body = $payload | ConvertTo-Json -Compress

$ts = [string][int][double]::Parse((Get-Date -UFormat %s))
$signedString = "$ts." + $body
$hmac = New-Object System.Security.Cryptography.HMACSHA256
$hmac.Key = [System.Text.Encoding]::UTF8.GetBytes($secret)
$hashBytes = $hmac.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($signedString))
$hexHash = ($hashBytes | ForEach-Object { $_.ToString("x2") }) -join ""
$signature = "sha256=$hexHash"

Write-Host "Sending simulated webhook: $Type $Amount VND - $Content" -ForegroundColor Cyan

try {
    $response = Invoke-WebRequest -Uri "$BackendUrl/api/v1/integrations/sepay/webhook" -Method Post -Headers @{ "X-SePay-Timestamp" = $ts; "X-SePay-Signature" = $signature } -ContentType "application/json" -Body $body -UseBasicParsing
    Write-Host "Status: $($response.StatusCode) - $($response.Content)" -ForegroundColor Green
} catch {
    Write-Host "Error: $($_.Exception.Message)" -ForegroundColor Red
    if ($_.Exception.Response) {
        $reader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
        Write-Host $reader.ReadToEnd() -ForegroundColor Red
    }
}
