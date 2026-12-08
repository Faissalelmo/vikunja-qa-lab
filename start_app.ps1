# Starts Vikunja for tests. Only this PC can reach it. -Fresh moves the old data away and starts empty.
# -RealLimits keeps the default login limit (10 per minute), for tests/test_login_limit.py only: the other tests need more.
param([switch]$Fresh, [switch]$RealLimits)
$app = Join-Path $PSScriptRoot '.app'
if (Get-NetTCPConnection -LocalPort 3456 -State Listen -ErrorAction SilentlyContinue) { Write-Host 'Already running: http://127.0.0.1:3456'; exit 0 }
$data = Join-Path $app 'data'
if ($Fresh -and (Test-Path $data)) { Rename-Item $data ('data-old-' + (Get-Date -Format yyyyMMdd-HHmmss)) }
New-Item -ItemType Directory -Force $data, "$data\files" | Out-Null
$env:VIKUNJA_SERVICE_INTERFACE = '127.0.0.1:3456'
$env:VIKUNJA_SERVICE_PUBLICURL = 'http://127.0.0.1:3456/'
$env:VIKUNJA_SERVICE_ROOTPATH = $data
$env:VIKUNJA_DATABASE_PATH = "$data\vikunja.db"
$env:VIKUNJA_FILES_BASEPATH = "$data\files"
if ($RealLimits) { Remove-Item Env:VIKUNJA_RATELIMIT_NOAUTHLIMIT -ErrorAction SilentlyContinue }
else { $env:VIKUNJA_RATELIMIT_NOAUTHLIMIT = '10000' }  # default is 10 per minute, which blocks the test suite
$bytes = New-Object byte[] 32
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$env:VIKUNJA_SERVICE_SECRET = [BitConverter]::ToString($bytes) -replace '-'
$p = Start-Process "$app\vikunja.exe" -WorkingDirectory $data -WindowStyle Hidden -PassThru -RedirectStandardOutput "$data\out.log" -RedirectStandardError "$data\err.log"
for ($i = 0; $i -lt 60; $i++) {
  Start-Sleep -Milliseconds 500
  try { $info = Invoke-RestMethod http://127.0.0.1:3456/api/v1/info; $mode = if ($RealLimits) { ' (real login limit: 10 per minute)' } else { '' }; Write-Host "Vikunja $($info.version) is running: http://127.0.0.1:3456$mode"; exit 0 } catch {}
  if ($p.HasExited) { break }
}
Write-Host 'Vikunja did not start. See .app\data\err.log'; exit 1
