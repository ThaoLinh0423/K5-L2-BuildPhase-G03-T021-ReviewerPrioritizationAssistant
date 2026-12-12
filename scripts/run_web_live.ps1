param(
    [ValidateSet("hermes", "fallback")]
    [string]$Mode = "hermes",
    [switch]$LocalDemo,
    [string]$RuntimeSecretsFile = "",
    [string]$JavaHome = (Join-Path $env:TEMP "t021-agent-tools\jdk-21.0.13.1+2"),
    [string]$MavenCmd = (Join-Path $env:TEMP "t021-agent-tools\apache-maven-3.9.12\bin\mvn.cmd")
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

if (-not [string]::IsNullOrWhiteSpace($RuntimeSecretsFile)) {
    if (-not (Test-Path $RuntimeSecretsFile)) {
        throw "RuntimeSecretsFile not found."
    }
    $secrets = Get-Content -Raw -Path $RuntimeSecretsFile | ConvertFrom-Json
    if ($secrets.internal_key -and [string]::IsNullOrWhiteSpace($env:AGENT_INTERNAL_KEY)) {
        $env:AGENT_INTERNAL_KEY = [string]$secrets.internal_key
    }
    if ($secrets.adapter_key -and [string]::IsNullOrWhiteSpace($env:AGENT_ADAPTER_KEY)) {
        $env:AGENT_ADAPTER_KEY = [string]$secrets.adapter_key
    }
    if ($secrets.hermes_key -and [string]::IsNullOrWhiteSpace($env:HERMES_API_KEY)) {
        $env:HERMES_API_KEY = [string]$secrets.hermes_key
    }
}

if ([string]::IsNullOrWhiteSpace($env:AGENT_INTERNAL_KEY)) {
    throw "AGENT_INTERNAL_KEY environment variable is required."
}
if ($Mode -eq "hermes" -and [string]::IsNullOrWhiteSpace($env:HERMES_API_KEY)) {
    throw "HERMES_API_KEY environment variable is required for hermes mode."
}
if ([string]::IsNullOrWhiteSpace($env:AGENT_ADAPTER_KEY)) {
    throw "AGENT_ADAPTER_KEY environment variable is required for plan preview and fallback."
}
if (-not $LocalDemo -and [string]::IsNullOrWhiteSpace($env:DB_PASSWORD)) {
    throw "DB_PASSWORD is required unless -LocalDemo is specified."
}

$env:JAVA_HOME = $JavaHome
$env:AGENT_ENABLED = "true"
$env:AGENT_MODE = $Mode
$env:AGENT_ADAPTER_BASE_URL = if ($env:AGENT_ADAPTER_BASE_URL) { $env:AGENT_ADAPTER_BASE_URL } else { "http://127.0.0.1:8765" }
$env:AGENT_INTERNAL_BASE_URL = if ($env:AGENT_INTERNAL_BASE_URL) { $env:AGENT_INTERNAL_BASE_URL } else { "http://127.0.0.1:8080" }
$env:HERMES_BASE_URL = if ($env:HERMES_BASE_URL) { $env:HERMES_BASE_URL } else { "http://127.0.0.1:8642" }
$env:HERMES_MODEL = if ($env:HERMES_MODEL) { $env:HERMES_MODEL } else { "gpt-6-sol" }
$env:HERMES_TIMEOUT_SECONDS = if ($env:HERMES_TIMEOUT_SECONDS) { $env:HERMES_TIMEOUT_SECONDS } else { "180" }
$env:AGENT_CAPABILITY_TTL_SECONDS = if ($env:AGENT_CAPABILITY_TTL_SECONDS) { $env:AGENT_CAPABILITY_TTL_SECONDS } else { "240" }

$mvnArgs = @("spring-boot:run")
if ($LocalDemo) {
    $mvnArgs = @("-Plocal-demo", "spring-boot:run", "-Dspring-boot.run.profiles=local-demo")
}

Write-Output "Starting Java backend in mode=$Mode localDemo=$LocalDemo"
Push-Location (Join-Path $RepoRoot "backend")
try {
    & $MavenCmd @mvnArgs
} finally {
    Pop-Location
}
