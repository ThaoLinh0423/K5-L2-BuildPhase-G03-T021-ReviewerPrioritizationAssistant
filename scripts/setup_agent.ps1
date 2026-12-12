param(
    [string]$ProfileDir = ".hermes-t021",
    [string]$PythonExe = ".venv\Scripts\python.exe"
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$TargetProfile = Join-Path $RepoRoot $ProfileDir
$PluginDest = Join-Path $TargetProfile "plugins\t021_quality"
$VenvPython = Join-Path $RepoRoot $PythonExe

if (-not (Test-Path $VenvPython)) {
    python -m venv (Join-Path $RepoRoot ".venv")
}

& $VenvPython -m pip install -r (Join-Path $RepoRoot "src\agent\requirements.txt")

New-Item -ItemType Directory -Force -Path $TargetProfile | Out-Null
New-Item -ItemType Directory -Force -Path $PluginDest | Out-Null
Copy-Item -Force (Join-Path $RepoRoot "src\agent\hermes\config.yaml") (Join-Path $TargetProfile "config.yaml")
Copy-Item -Force (Join-Path $RepoRoot "src\agent\hermes\system_prompt.md") (Join-Path $TargetProfile "system_prompt.md")
Copy-Item -Force (Join-Path $RepoRoot "src\agent\hermes\plugins\t021_quality\plugin.yaml") (Join-Path $PluginDest "plugin.yaml")
Copy-Item -Force (Join-Path $RepoRoot "src\agent\hermes\plugins\t021_quality\__init__.py") (Join-Path $PluginDest "__init__.py")

$PluginConfig = @{
    repo_root = $RepoRoot
    python_exe = $VenvPython
} | ConvertTo-Json -Depth 2
Set-Content -Path (Join-Path $PluginDest "plugin_config.json") -Value $PluginConfig -Encoding UTF8

Write-Output "Prepared isolated profile and t021_quality plugin at $TargetProfile without modifying personal Hermes config."
