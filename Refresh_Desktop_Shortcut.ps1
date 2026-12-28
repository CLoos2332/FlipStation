param(
    [Parameter(Mandatory=$true)][string]$AppDirectory,
    [Parameter(Mandatory=$true)][string]$PythonExecutable
)
$ErrorActionPreference = 'Stop'
$AppDirectory = (Resolve-Path -LiteralPath $AppDirectory).Path
$PythonExecutable = (Resolve-Path -LiteralPath $PythonExecutable).Path
$AppScript = Join-Path $AppDirectory 'flipstation.py'
$IconPath = Join-Path $AppDirectory 'FlipStation.ico'
if (-not (Test-Path -LiteralPath $AppScript -PathType Leaf)) { throw "FlipStation application script not found: $AppScript" }
if (-not (Test-Path -LiteralPath $IconPath -PathType Leaf)) { throw "FlipStation icon not found: $IconPath" }
$Desktop = [Environment]::GetFolderPath('Desktop')
$ShortcutPath = Join-Path $Desktop 'FlipStation.lnk'
$Shell = New-Object -ComObject WScript.Shell
$Shortcut = $Shell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = $PythonExecutable
$Shortcut.Arguments = '"' + $AppScript + '"'
$Shortcut.WorkingDirectory = $AppDirectory
$Shortcut.IconLocation = $IconPath + ',0'
$Shortcut.Description = 'FlipStation Reselling Intelligence'
$Shortcut.Save()
Write-Output "Desktop shortcut refreshed: $ShortcutPath"
