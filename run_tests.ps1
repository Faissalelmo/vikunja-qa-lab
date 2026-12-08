# Runs the whole test suite and saves the result in results\runs\<date-time>\junit.xml, for the dashboard.
# Needs start_app.ps1 first. The real login limit tests are separate (see README).
Set-Location $PSScriptRoot
$out = 'results/runs/' + (Get-Date -Format 'yyyyMMdd-HHmm')
New-Item -ItemType Directory -Force $out | Out-Null
& .venv\Scripts\python.exe -m pytest -q -p no:cacheprovider -rfxX --junitxml="$out/junit.xml"
$code = $LASTEXITCODE
& .venv\Scripts\python.exe dashboard\clean_junit.py "$out/junit.xml"   # no computer name or local path in the file
Write-Host "Result saved in $out/junit.xml"
exit $code
