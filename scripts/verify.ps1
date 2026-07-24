param(
    [string]$PythonCommand = "python",
    [string]$PnpmCommand = "pnpm"
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot

function Assert-LastExitCode {
    param([string]$Step)

    if ($LASTEXITCODE -ne 0) {
        throw "$Step failed with exit code $LASTEXITCODE."
    }
}

Push-Location $projectRoot
try {
    & $PythonCommand -m ruff format --check apps/api
    Assert-LastExitCode "Backend format"

    & $PythonCommand -m ruff check apps/api
    Assert-LastExitCode "Backend lint"

    & $PythonCommand -m mypy apps/api/agrisense_api
    Assert-LastExitCode "Backend type check"

    & $PythonCommand -m pytest apps/api/tests
    Assert-LastExitCode "Backend tests"

    & $PnpmCommand web:lint
    Assert-LastExitCode "Frontend lint"

    & $PnpmCommand web:typecheck
    Assert-LastExitCode "Frontend type check"

    & $PnpmCommand web:test
    Assert-LastExitCode "Frontend tests"

    & $PnpmCommand web:build
    Assert-LastExitCode "Frontend build"
}
finally {
    Pop-Location
}
