[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateSet('ramp-up', 'spike', 'repeated-burst', 'variable')]
    [string]$Workload,
    [Parameter(Mandatory)]
    [ValidatePattern('^[0-9]{8}T[0-9]{6}Z$')]
    [string]$RunId
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$results = Join-Path $repo 'experiments/results'
$scripts = Join-Path $repo 'load-tests/k6'
$stem = "$Workload-$RunId"
$metadataPath = Join-Path $results "$stem-metadata.json"
$datasetPath = Join-Path $repo "experiments/datasets/$stem-traffic.csv"
$summaryPath = Join-Path $results "$stem-k6-summary.json"
$receiptPath = Join-Path $results "$stem-k6-execution.json"

if (!(Test-Path -LiteralPath $datasetPath -PathType Leaf)) {
    throw 'Start the collector and wait for its ready message before launching k6.'
}
$metadata = Get-Content -LiteralPath $metadataPath -Raw | ConvertFrom-Json
if ($metadata.run_id -cne $RunId -or $metadata.experiment -cne $Workload -or
    $metadata.status -cne 'collecting' -or !$metadata.http_preflight -or
    !$metadata.prometheus_metric_verification) {
    throw 'The matching collector is not ready or has not passed preflight.'
}
$remaining = (([DateTimeOffset]$metadata.collector_started_utc).AddSeconds(
    $metadata.collection_duration_seconds
) - [DateTimeOffset]::UtcNow).TotalSeconds
if ($remaining -le ($metadata.configured_arrival_rate.active_duration_seconds +
        2 * $metadata.sampling_interval_seconds)) {
    throw 'The collector no longer has enough time left. Use a fresh run ID.'
}
foreach ($path in @($summaryPath, $receiptPath, (Join-Path $results "$stem-validation.json"),
        (Join-Path $results "$stem-summary.md"))) {
    if (Test-Path -LiteralPath $path) {
        throw "Output already exists: $path. Use a fresh run ID."
    }
}

$image = 'grafana/k6:0.57.0'
$docker = (Get-Command docker -CommandType Application | Select-Object -First 1).Source
$imageId = & $docker image inspect $image --format '{{.Id}}'
if ($LASTEXITCODE -ne 0) {
    throw "The pinned image $image must be available locally before starting the collector."
}
$stagedName = ".$stem-$([Guid]::NewGuid().ToString('N'))-k6.json"
$stagedPath = Join-Path $results $stagedName
$arguments = @(
    'run', '--rm', '--pull=never', '-v', "${scripts}:/scripts:ro", '-v', "${results}:/results",
    '-e', 'BASE_URL=http://host.docker.internal:8080', $imageId, 'run',
    "--summary-export=/results/$stagedName", "/scripts/m5-$Workload.js"
)
$mutex = [Threading.Mutex]::new($false, 'MtechProjectMilestone5K6')
$acquired = $false
try {
    $acquired = $mutex.WaitOne(0)
    if (!$acquired) {
        throw 'Another Milestone 5 workload is already running.'
    }
    $stream = [IO.File]::Open($receiptPath, 'CreateNew', 'Write', 'None')
    $writer = [IO.StreamWriter]::new($stream, [Text.UTF8Encoding]::new($false))
    $receipt = [ordered]@{
        workload = $Workload
        run_id = $RunId
        executable = $docker
        arguments = $arguments
        image = $image
        image_id = $imageId
        target_url = 'http://host.docker.internal:8080/api/test'
        started_utc = [DateTimeOffset]::UtcNow.ToString('o')
        finished_utc = $null
        exit_code = $null
        summary_published = $false
    }
    try {
        & $docker @arguments
        $receipt.exit_code = $LASTEXITCODE
        if (Test-Path -LiteralPath $stagedPath -PathType Leaf) {
            [IO.File]::Move($stagedPath, $summaryPath)
            $receipt.summary_published = $true
        }
        if ($receipt.exit_code -ne 0 -or !$receipt.summary_published) {
            throw "k6 did not complete with an exported summary (exit $($receipt.exit_code))."
        }
    } finally {
        $receipt.finished_utc = [DateTimeOffset]::UtcNow.ToString('o')
        try {
            $writer.WriteLine(($receipt | ConvertTo-Json -Depth 4))
        } finally {
            $writer.Dispose()
        }
    }
} finally {
    if ($acquired) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
