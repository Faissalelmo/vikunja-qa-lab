# Runs the load tests and saves one result file per step in results\load\<date-time>. Needs start_app.ps1 first and k6.
# The team test takes about 7 minutes, the write test about 4. -Quick runs each step for 15 seconds only.
param([switch]$Quick, [int[]]$Users = @(1, 10, 25, 50, 100), [int[]]$Rates = @(5, 10, 20, 40, 80))
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$k6 = (Get-Command k6 -ErrorAction SilentlyContinue).Source
if (-not $k6) { $k6 = 'C:\Program Files\k6\k6.exe' }
$log = Join-Path $PSScriptRoot '.app\data\out.log'
$out = 'results/load/' + (Get-Date -Format 'yyyyMMdd-HHmm')
New-Item -ItemType Directory -Force $out | Out-Null
try { Invoke-RestMethod http://127.0.0.1:3456/api/v1/info | Out-Null } catch { Write-Host 'Vikunja is not running: start it with start_app.ps1'; exit 3 }

function Measure-Locked { @(Select-String -Path $log -SimpleMatch 'database is locked').Count }

# Adds what only this script can see: the cause in the app log and the tasks really saved.
function Add-Facts($file, $lockedBefore, $output) {
  $utf8 = New-Object Text.UTF8Encoding($false)
  $r = [IO.File]::ReadAllText((Resolve-Path $file), $utf8) | ConvertFrom-Json
  $r | Add-Member locked_in_app_log ((Measure-Locked) - $lockedBefore)
  $saved = $output | Select-String 'saved_tasks=(\d+)' | Select-Object -First 1
  if ($saved) { $r | Add-Member saved_tasks ([int]$saved.Matches[0].Groups[1].Value) }
  [IO.File]::WriteAllText((Resolve-Path $file), ($r | ConvertTo-Json -Depth 5), $utf8)
}

function Invoke-K6($script, $vars, $file) {
  $before = Measure-Locked
  $k6Args = @('run', '-q') + ($vars | ForEach-Object { '-e', $_ }) + @($script)
  # k6 writes its log lines to stderr; Windows PowerShell would treat them as errors and stop.
  $ErrorActionPreference = 'Continue'
  $output = & $k6 @k6Args 2>&1 | ForEach-Object { "$_" }
  $ErrorActionPreference = 'Stop'
  $output | Where-Object { $_ -match '^(team|writes) ' } | Write-Host
  $output | Where-Object { $_ -match 'unexpected' } | Select-Object -First 3 | Write-Host
  Add-Facts $file $before $output
}

$teamSeconds = if ($Quick) { 15 } else { 60 }
$writeSeconds = if ($Quick) { 15 } else { 30 }
foreach ($u in $Users) {
  Invoke-K6 'load/team.js' @("USERS=$u", "SECONDS=$teamSeconds", "OUT=$out") ("$out/team-{0:D3}.json" -f $u)
}
foreach ($r in $Rates) {
  Invoke-K6 'load/writes.js' @("RATE=$r", "SECONDS=$writeSeconds", "OUT=$out") ("$out/writes-{0:D3}.json" -f $r)
}
Write-Host "Results saved in $out"
exit 0  # missed targets are results, not a failure of this script (k6 itself exits with 99 then)
