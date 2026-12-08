# Stops only the Vikunja that belongs to this project.
$exe = Join-Path $PSScriptRoot '.app\vikunja.exe'
Get-Process vikunja -ErrorAction SilentlyContinue | Where-Object Path -eq $exe | Stop-Process -Confirm:$false
Write-Host 'Stopped'
