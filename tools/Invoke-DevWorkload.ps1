param(
    [ValidateSet('Normal','Gaming')][string]$Profile = 'Normal',
    [Parameter(Mandatory=$true)][string]$FilePath,
    [string[]]$ArgumentList = @()
)
$ErrorActionPreference = 'Stop'

$WorkerLimit = if ($Profile -eq 'Gaming') { 1 } else { 4 }
$Priority = if ($Profile -eq 'Gaming') { 'Idle' } else { 'BelowNormal' }
$Environment = @{
    FLIPSTATION_WORKERS = "$WorkerLimit"
    CMAKE_BUILD_PARALLEL_LEVEL = "$WorkerLimit"
    CARGO_BUILD_JOBS = "$WorkerLimit"
    MAKEFLAGS = "-j$WorkerLimit"
    OMP_NUM_THREADS = "$WorkerLimit"
    OPENBLAS_NUM_THREADS = "$WorkerLimit"
    NUMEXPR_NUM_THREADS = "$WorkerLimit"
}
$Previous = @{}
foreach ($Name in $Environment.Keys) {
    $Current = Get-Item -Path "Env:$Name" -ErrorAction SilentlyContinue
    $Previous[$Name] = if ($Current) { $Current.Value } else { $null }
    Set-Item -Path "Env:$Name" -Value $Environment[$Name]
}

$Process = $null
$ExitCode = 1
try {
    Write-Output "Starting local task with $Profile profile ($WorkerLimit worker(s), $Priority priority)."
    $EscapedArguments = foreach ($Argument in $ArgumentList) {
        $Value = ([string]$Argument).Replace('\','\\').Replace('"','\"')
        '"' + $Value + '"'
    }
    $CommandLine = $EscapedArguments -join ' '
    $Process = Start-Process -FilePath $FilePath -ArgumentList $CommandLine -PassThru -NoNewWindow
    if (-not $Process.HasExited) {
        try { $Process.PriorityClass = $Priority }
        catch { Write-Warning "Could not set child priority to $Priority; worker limits remain active." }
    }
    $Process.WaitForExit()
    $Process.Refresh()
    $ExitCode = $Process.ExitCode
} finally {
    foreach ($Name in $Environment.Keys) {
        if ($null -eq $Previous[$Name]) { Remove-Item -Path "Env:$Name" -ErrorAction SilentlyContinue }
        else { Set-Item -Path "Env:$Name" -Value $Previous[$Name] }
    }
}
exit $ExitCode
