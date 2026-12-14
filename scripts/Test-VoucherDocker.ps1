#requires -Version 7.0
# Exercise one local Linux container on Windows. No mounts, push or image tag replacement.
[CmdletBinding()]
param(
    [string]$AuditPython,
    [switch]$Browser,
    [ValidatePattern('^sha256:[0-9a-f]{64}$')][string]$ImageId
)
$ErrorActionPreference = 'Stop'

function Wait-VoucherHealth([string]$Pipe, [string]$Id) {
    $timer = [Diagnostics.Stopwatch]::StartNew()
    do {
        $json = docker.exe --host $Pipe inspect --type container --format '{{json .State.Health}}' $Id
        if ($LASTEXITCODE) { throw 'Docker health inspection failed.' }
        $health = $json | ConvertFrom-Json
        if ($health.Status -eq 'healthy' -and $health.Log.Count -gt 0 -and
            $health.Log[-1].ExitCode -eq 0 -and $health.FailingStreak -eq 0) {
            return $health
        }
        if ($health.Status -ne 'starting') { throw 'Missing or failing Docker HEALTHCHECK.' }
        Start-Sleep -Seconds 1
    } while ($timer.Elapsed.TotalSeconds -lt 75)
    throw 'Docker health probe timed out.'
}

function Test-VoucherPayload([string]$Pipe, [string]$Id) {
    # Read filenames and hashes only. The allowlist is also tested against a fixed set in tests/.
    $code = @'
import hashlib, json, platform
from pathlib import Path
files = {p.as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
         for p in Path(".").rglob("*") if p.is_file()}
print(json.dumps(dict(files=files, python=platform.python_version())))
'@
    $json = docker.exe --host $Pipe exec $Id python -c $code
    if ($LASTEXITCODE) { throw 'Cannot read application fingerprints.' }
    $payload = $json | ConvertFrom-Json -AsHashtable
    $names = @(Get-Content -LiteralPath .dockerignore | Where-Object { $_.StartsWith('!') } |
        ForEach-Object { $_.Substring(1) })
    if ($names.Count -ne 19 -or $payload.files.Count -ne $names.Count) {
        throw 'Unexpected application file set.'
    }
    foreach ($name in $names) {
        if ($payload.files[$name] -ne (Get-FileHash -Algorithm SHA256 -LiteralPath $name).Hash) {
            throw "File missing or changed in /app: $name"
        }
    }
    $pip = docker.exe --host $Pipe exec $Id python -m pip --no-cache-dir check
    if ($LASTEXITCODE) { throw 'Inconsistent Python dependencies in container.' }
    return [ordered]@{files_matched=$names.Count; python=$payload.python; pip_check='PASS'}
}

function Get-VoucherPort([string]$Pipe, [string]$Id) {
    $address = docker.exe --host $Pipe port $Id 8080/tcp
    if ($LASTEXITCODE -or $address -notmatch '^127\.0\.0\.1:[0-9]+$') { throw 'Missing loopback port.' }
    return ([uri]"http://$address").Port
}

function Test-VoucherGrid([string]$Python, [int]$Port) {
    $json = & $Python -m scripts.check_service $Port
    if ($LASTEXITCODE) { throw 'Aggregate agreement check failed.' }
    $audit = $json | ConvertFrom-Json
    if (!$audit.phase05_match -or !$audit.offline_match -or $audit.openapi -ne 'PASS') {
        throw 'Missing audit result.'
    }
    return $audit
}

function Test-VoucherRecovery([string]$Pipe, [string]$Id, [string]$Python, $Before) {
    docker.exe --host $Pipe restart --time 5 $Id | Out-Null
    if ($LASTEXITCODE) { throw 'Test container restart failed.' }
    $probe = Wait-VoucherHealth $Pipe $Id
    # Docker can select a different ephemeral port on restart.
    $after = Test-VoucherGrid $Python (Get-VoucherPort $Pipe $Id)
    if ($Before.final_errors -lt 1 -or $after.initial_errors -ne 0 -or
        $after.canonical_sha256 -cne $Before.canonical_sha256) {
        throw 'Error counter did not reset or scenarios changed after restart.'
    }
    $lines = docker.exe --host $Pipe logs $Id 2>&1
    if ($LASTEXITCODE -or ($lines -match 'private-marker|\?capacity=|\?cost=')) {
        throw 'Unavailable or unredacted container log.'
    }
    $events = @($lines | ForEach-Object { [string]$_ | ConvertFrom-Json })
    $requests = @($events | Where-Object event -eq 'request')
    if (@($events | Where-Object event -eq 'service_ready').Count -ne 2 -or
        @($events | Where-Object event -eq 'service_stopped').Count -ne 1 -or
        @($requests | Where-Object status -eq 422).Count -lt 10 -or
        @($requests | Where-Object status -ge 500).Count -or
        @($events | Where-Object event -eq 'request_failed').Count) {
        throw 'Unexpected lifecycle or request events.'
    }
    return [ordered]@{
        health=$probe.Status; last_probe_exit=$probe.Log[-1].ExitCode
        initial_errors=$after.initial_errors; final_errors=$after.final_errors
        cases=$after.cases; canonical_sha256=$after.canonical_sha256; openapi=$after.openapi
        request_events=$requests.Count; server_errors=0; marker_in_log=$false
    }
}

if (!(Get-Command docker.exe -CommandType Application -ErrorAction SilentlyContinue)) {
    throw 'Docker CLI unavailable. See docs/PRODUCTION_ENGINEERING.md. No container tested.'
}
if ($env:DOCKER_HOST -or $env:BUILDKIT_HOST -or $env:BUILDX_BUILDER) {
    throw 'Custom Docker or builder target detected. Use a local Docker Desktop context.'
}
$endpoint = docker.exe context inspect --format '{{.Endpoints.docker.Host}}'
if ($LASTEXITCODE -or $endpoint -notmatch '^npipe:////\./pipe/(docker_engine|dockerDesktopLinuxEngine)$') {
    throw 'Use the local Docker Desktop Linux engine through its Windows named pipe.'
}
$os = docker.exe --host $endpoint info --format '{{.OSType}}'
if ($LASTEXITCODE -or $os -ne 'linux') { throw 'Start the local Linux engine in Docker Desktop.' }
$engine = docker.exe --host $endpoint version --format '{{.Server.Version}}'
if ($LASTEXITCODE) { throw 'Docker version unavailable.' }
$started = [DateTimeOffset]::UtcNow.ToString('o')
$container = $null
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    $image = $ImageId
    if (!$image) {
        $image = docker.exe --host $endpoint build --builder default --quiet .
        if ($LASTEXITCODE -or $image -notmatch '^sha256:[a-f0-9]{64}$') { throw 'Docker build failed.' }
    }
    $platform = docker.exe --host $endpoint image inspect --format '{{.Os}}/{{.Architecture}}' $image
    if ($LASTEXITCODE -or $platform -notlike 'linux/*') { throw 'Unexpected image platform.' }
    $id = docker.exe --host $endpoint run --pull=never --rm --detach --read-only --cap-drop=ALL --security-opt=no-new-privileges --publish 127.0.0.1::8080 $image
    if ($LASTEXITCODE -or $id -notmatch '^[a-f0-9]{64}$') { throw 'Container startup failed.' }
    $container = $id
    $port = Get-VoucherPort $endpoint $container
    $check = & (Join-Path $PSScriptRoot 'Test-VoucherService.ps1') -Port $port
    if ($check.result -ne 'PASS') { throw 'Container endpoint check failed.' }
    $details = docker.exe --host $endpoint inspect --type container --format '{{json .}}' $container
    if ($LASTEXITCODE) { throw 'Cannot inspect container.' }
    $runtime = $details | ConvertFrom-Json
    $hostConfig = $runtime.HostConfig
    if ($runtime.Config.User -ne '10001:10001' -or !$hostConfig.ReadonlyRootfs -or
        !$hostConfig.AutoRemove -or $runtime.Mounts.Count -ne 0 -or
        'ALL' -notin $hostConfig.CapDrop -or !($hostConfig.SecurityOpt -match '^no-new-privileges(:true)?$')) {
        throw 'Container runtime restrictions differ from specification.'
    }
    $payload = Test-VoucherPayload $endpoint $container
    $full = $null
    if ($AuditPython) {
        $full = Test-VoucherGrid $AuditPython $port
    }
    $ui = 'not_run'
    if ($Browser) {
        $previous = $env:VOUCHER_PORT
        try {
            $env:VOUCHER_PORT = [string]$port
            $lines = node tests/dashboard.cjs
            if ($LASTEXITCODE -or !($lines -match '^PASS:')) { throw 'Browser checks failed.' }
            $lines | ForEach-Object { Write-Verbose $_ }
            $ui = 'PASS'
        } finally { $env:VOUCHER_PORT = $previous }
    }
    $health = Wait-VoucherHealth $endpoint $container
    $recovery = $null
    if ($AuditPython) {
        $recovery = Test-VoucherRecovery $endpoint $container $AuditPython $full
    }
    $evidence = [ordered]@{
        result='PASS'; started_utc=$started; engine=$engine; platform=$platform; image=$image
        version=$check.version; receipt=$check.receipt; slots=$check.slots
        health=$health.Status; last_probe_exit=$health.Log[-1].ExitCode; failing_streak=$health.FailingStreak
        http=$check.result; invalid_status=$check.invalid_status; custom_cost_interval=$check.custom_cost_interval
        runtime=[ordered]@{user=$runtime.Config.User; read_only=$hostConfig.ReadonlyRootfs; mounts=$runtime.Mounts.Count
            cap_drop=$hostConfig.CapDrop; security=$hostConfig.SecurityOpt; loopback=$true}
        payload=$payload; audit=$full; browser=$ui; reused_image=[bool]$ImageId; recovery=$recovery
    }
} finally {
    try {
        if ($container) {
            docker.exe --host $endpoint stop --time 5 $container | Out-Null
            if ($LASTEXITCODE) { throw "Check container $container manually." }
            for ($i=0; $i -lt 20; $i++) {
                $left = docker.exe --host $endpoint container ls --all --quiet --no-trunc --filter "id=$container"
                if ($LASTEXITCODE) { throw 'Could not verify container cleanup.' }
                if (!$left) { break }
                Start-Sleep -Milliseconds 250
            }
            if ($left) { throw 'Test container still present.' }
        }
    } finally { Pop-Location }
}
$evidence['test_container_removed'] = $true
$evidence['finished_utc'] = [DateTimeOffset]::UtcNow.ToString('o')
[pscustomobject]$evidence
