#requires -Version 7.0
# Check the HTTP contract only. A passing result does not identify the server runtime.
[CmdletBinding()]
param([ValidateRange(1,65535)][int]$Port = 8765)
$ErrorActionPreference = 'Stop'
$origin = "http://127.0.0.1:$Port"
$options = @{ NoProxy=$true; TimeoutSec=5; MaximumRedirection=0 }
$health = $null
for ($i=0; $i -lt 30; $i++) {
    try {
        $health = Invoke-RestMethod -Uri "$origin/healthz" @options
        break
    } catch {
        Start-Sleep -Milliseconds 500
    }
}
if (!$health) { throw 'Service unavailable. Check the loopback port and startup logs.' }
$receipt = Join-Path (Split-Path -Parent $PSScriptRoot) 'docs/phase05/completed.json'
$digest = (Get-FileHash -Algorithm SHA256 -LiteralPath $receipt).Hash
if ($health.mode -ne 'aggregates_only' -or $health.receipt -ne $digest) {
    throw 'Unexpected service or evidence version.'
}
$page = Invoke-WebRequest -Uri "$origin/" @options
if ($page.Content -notmatch 'Voucher Lab') { throw 'Dashboard unavailable.' }
foreach ($asset in 'style.css','app.js','mark.svg') {
    $response = Invoke-WebRequest -Uri "$origin/$asset" @options
    if ($response.StatusCode -ne 200 -or !$response.RawContentLength) { throw 'Missing asset.' }
}
$case = Invoke-RestMethod -Uri "$origin/api/v1/scenario?capacity=20&value=1&cost=0.005" @options
$other = Invoke-RestMethod -Uri "$origin/api/v1/scenario?capacity=40&value=1&cost=0.006" @options
$invalid = Invoke-WebRequest -Uri "$origin/api/v1/scenario?capacity=30&value=1&cost=0" -SkipHttpErrorCheck @options
$sample = $case.methods.overall_dr.policies.U
$custom = $other.methods.overall_dr.policies.U
if ($case.receipt -ne $digest -or $case.current.slots -ne 25435 -or
    $case.current.swaps -ne 8852 -or $case.hypothetical -ne $true -or
    [math]::Abs($case.primary.point - 4.75452960784916) -gt 1e-8 -or
    [math]::Abs($sample.net - 12.518420719807164) -gt 1e-8 -or
    $sample.interval.Count -ne 2 -or $sample.interval[0] -ge 0 -or $sample.interval[1] -le 0 -or
    $other.current.slots -ne 50870 -or $other.primary.point -ne $case.primary.point -or
    'interval' -notin $custom.PSObject.Properties.Name -or $null -ne $custom.interval -or
    $invalid.StatusCode -ne 422) { throw 'HTTP contract verification failed.' }
[pscustomobject]@{
    result='PASS'
    version=$health.version
    receipt=$health.receipt
    slots=$case.current.slots
    invalid_status=$invalid.StatusCode
    custom_cost_interval='absent'
}
