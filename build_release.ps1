param(
    [string]$OutputDirectory = (Join-Path $PSScriptRoot 'dist'),
    [string]$ExpectedTag = ''
)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$Python = (Get-Command python.exe -ErrorAction Stop).Source
$env:FLIPSTATION_SOURCE = $Root
$Version = (& $Python -c "import os,sys; sys.path.insert(0,os.environ['FLIPSTATION_SOURCE']); from version import VERSION; print(VERSION)" 2>$null).Trim()
if ($LASTEXITCODE -ne 0 -or $Version -notmatch '^\d+\.\d+\.\d+$') {
    throw 'Could not read a valid application version from version.py.'
}
if ($ExpectedTag) {
    $TagVersion = $ExpectedTag -replace '^v', ''
    if ($TagVersion -ne $Version) {
        throw "Release tag $ExpectedTag does not match application version $Version."
    }
}

$OutputDirectory = [IO.Path]::GetFullPath($OutputDirectory)
New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
$Stage = Join-Path ([IO.Path]::GetTempPath()) ("FlipStation-package-" + [guid]::NewGuid().ToString('N'))
$PackageRoot = Join-Path $Stage 'FlipStation'
New-Item -ItemType Directory -Path $PackageRoot -Force | Out-Null

$Files = @(
    'CHANGELOG.md', 'Create_Desktop_Shortcut.bat', 'FlipStation.ico', 'FlipStation_icon.png',
    'README.md', 'Refresh_Desktop_Shortcut.ps1', 'Run_FlipStation.bat',
    'Run_FlipStation_Debug.bat', 'Run_Tests.bat', 'build_release.ps1', 'deal_scoring.py',
    'ebay_client.py', 'feed_matching.py', 'flipstation.py', 'inventory.py', 'maintenance.py', 'requirements.txt',
    'resale_math.py', 'update_helper.py', 'updater.py', 'version.py'
)
foreach ($RelativePath in $Files) {
    $Source = Join-Path $Root $RelativePath
    if (-not (Test-Path -LiteralPath $Source -PathType Leaf)) {
        throw "Required release file is missing: $RelativePath"
    }
    Copy-Item -LiteralPath $Source -Destination (Join-Path $PackageRoot $RelativePath)
}
foreach ($Directory in @('tests', 'docs')) {
    $Source = Join-Path $Root $Directory
    if (Test-Path -LiteralPath $Source -PathType Container) {
        Get-ChildItem -LiteralPath $Source -File -Recurse | Where-Object {
            $_.FullName -notmatch '[\\/]__pycache__[\\/]'
        } | Where-Object { $_.Name -ne 'DEVELOPMENT_PROGRESS.md' } | ForEach-Object {
            $Relative = $_.FullName.Substring($Root.Length).TrimStart('\','/')
            $Target = Join-Path $PackageRoot $Relative
            New-Item -ItemType Directory -Path (Split-Path -Parent $Target) -Force | Out-Null
            Copy-Item -LiteralPath $_.FullName -Destination $Target
        }
    }
}

$ArchiveName = "FlipStation_v${Version}_Windows.zip"
$Archive = Join-Path $OutputDirectory $ArchiveName
$Checksum = "$Archive.sha256"
$Notes = Join-Path $OutputDirectory 'RELEASE_NOTES.md'
if (Test-Path -LiteralPath $Archive) { Remove-Item -LiteralPath $Archive -Force }
Compress-Archive -Path $PackageRoot -DestinationPath $Archive -CompressionLevel Optimal

$env:FLIPSTATION_ARCHIVE = $Archive
$env:FLIPSTATION_VERSION = $Version
$env:FLIPSTATION_STAGE = Join-Path $Stage 'verified'
& $Python -c "import os,sys; from pathlib import Path; sys.path.insert(0,os.environ['FLIPSTATION_SOURCE']); from update_helper import safe_extract; safe_extract(Path(os.environ['FLIPSTATION_ARCHIVE']), Path(os.environ['FLIPSTATION_STAGE']), os.environ['FLIPSTATION_VERSION'])"
if ($LASTEXITCODE -ne 0) { throw 'Generated release ZIP failed updater package validation.' }

$Hash = (Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash.ToLowerInvariant()
Set-Content -LiteralPath $Checksum -Value "$Hash  $ArchiveName" -Encoding ascii
$ChangeLog = Get-Content -LiteralPath (Join-Path $Root 'CHANGELOG.md') -Raw
$EscapedVersion = [regex]::Escape($Version)
$ReleaseMatch = [regex]::Match($ChangeLog, "(?ms)^##\s+v$EscapedVersion\s*\r?\n(.+?)(?=^##\s|\z)")
if ($ExpectedTag -and -not $ReleaseMatch.Success) {
    throw "CHANGELOG.md has no release notes section for v$Version."
}
$NotesBody = if ($ReleaseMatch.Success) { $ReleaseMatch.Groups[1].Value.Trim() } else { 'Development package. No release was published.' }
$NotesText = "# FlipStation v$Version`r`n`r`n$NotesBody`r`n`r`nThe attached checksum contains the SHA-256 digest for the Windows ZIP. The package was validated by the application safe archive validator before release.`r`n"
Set-Content -LiteralPath $Notes -Value $NotesText -Encoding utf8
Write-Output "Version: $Version"
Write-Output "Package: $Archive"
Write-Output "SHA-256: $Hash"
Write-Output "Checksum: $Checksum"
Write-Output "Release notes: $Notes"
Remove-Item -LiteralPath $Stage -Recurse -Force
