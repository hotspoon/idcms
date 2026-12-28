param(
    [Parameter(Position = 0)]
    [ValidateSet('setup', 'test', 'lint', 'typecheck', 'build', 'dev-api', 'dev-web', 'openapi', 'migrate', 'migration-sql', 'seed-identity', 'seed-cases', 'seed-ingestion', 'help')]
    [string]$Target = 'help',

    [string]$Profile = 'offline',
    [string]$Username
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Backend = Join-Path $ProjectRoot 'backend'
$Frontend = Join-Path $ProjectRoot 'frontend'

function Invoke-Checked {
    param(
        [string]$Command,
        [string[]]$Arguments = @(),
        [string]$WorkingDirectory = $ProjectRoot
    )

    $resolvedCommand = $Command
    if (-not (Get-Command $Command -ErrorAction SilentlyContinue)) {
        $userUv = Join-Path $HOME '.local\bin\uv.exe'
        if ($Command -eq 'uv' -and (Test-Path $userUv)) {
            $resolvedCommand = $userUv
        }
        else {
            throw "Required command '$Command' was not found on PATH. Install it or add its directory to PATH."
        }
    }

    Push-Location $WorkingDirectory
    try {
        & $resolvedCommand @Arguments
        if ($LASTEXITCODE -ne 0) {
            throw "Command failed with exit code $LASTEXITCODE`: $resolvedCommand $($Arguments -join ' ')"
        }
    }
    finally {
        Pop-Location
    }
}

function Assert-OfflineProfile {
    if ($Profile -ne 'offline') {
        throw 'Only the offline profile is enabled.'
    }
}

function Show-Help {
    @'
Windows targets for IDCMS

Usage:
  .\make.ps1 <target> [options]

Targets:
  setup          Install locked backend and frontend dependencies
  test           Run backend and frontend tests
  lint           Run Ruff and frontend ESLint
  typecheck      Run frontend TypeScript checks
  build          Build the frontend
  dev-api        Start the offline API
  dev-web        Start the Vite frontend
  migrate        Apply the offline SQLite migrations
  migration-sql  Print SQL Server migration DDL
  seed-identity  Seed one identity, for example -Username collector-a
  seed-cases     Seed synthetic collection cases
  seed-ingestion Seed synthetic customer/team references for feed fixtures
  openapi        Regenerate the OpenAPI contract

Options:
  -Profile offline
  -Username collector-a
'@
}

switch ($Target) {
    'help' {
        Show-Help
    }
    'setup' {
        Invoke-Checked 'uv' @('sync', '--locked') $Backend
        Invoke-Checked 'npm' @('ci', '--no-audit', '--no-fund') $Frontend
    }
    'test' {
        Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'pytest') $Backend
        Invoke-Checked 'npm' @('test') $Frontend
    }
    'lint' {
        Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'ruff', 'check', '.') $Backend
        Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'ruff', 'format', '--check', '.') $Backend
        Invoke-Checked 'npm' @('run', 'lint') $Frontend
    }
    'typecheck' {
        Invoke-Checked 'npm' @('run', 'typecheck') $Frontend
    }
    'build' {
        Invoke-Checked 'npm' @('run', 'build') $Frontend
    }
    'dev-api' {
        Assert-OfflineProfile
        $env:DATABASE_URL = 'sqlite+pysqlite:///data/idcms.sqlite'
        Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000', '--workers', '1') $Backend
    }
    'dev-web' {
        Assert-OfflineProfile
        Invoke-Checked 'npm' @('run', 'dev') $Frontend
    }
    'openapi' {
        $temporaryContract = Join-Path $ProjectRoot 'contracts/openapi.json.tmp'
        try {
            Push-Location $Backend
            & uv run --locked --no-sync python -c "import json; from app.main import app; print(json.dumps(app.openapi(), indent=2))" | Set-Content -Path $temporaryContract -Encoding utf8
            if ($LASTEXITCODE -ne 0) { throw "OpenAPI generation failed with exit code $LASTEXITCODE" }
            Move-Item -Force $temporaryContract (Join-Path $ProjectRoot 'contracts/openapi.json')
        }
        finally {
            Pop-Location
            if (Test-Path $temporaryContract) { Remove-Item -Force $temporaryContract }
        }
    }
    'migrate' {
        Assert-OfflineProfile
        $env:DATABASE_URL = 'sqlite+pysqlite:///data/idcms.sqlite'
        Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'alembic', '-x', 'create=true', 'upgrade', 'head') $Backend
    }
    'migration-sql' {
        Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'alembic', '-x', 'dialect=mssql', 'upgrade', 'head', '--sql') $Backend
    }
    'seed-identity' {
        Assert-OfflineProfile
        if ([string]::IsNullOrWhiteSpace($Username)) { throw 'Use -Username, for example -Username collector-a.' }
        $env:DATABASE_URL = 'sqlite+pysqlite:///data/idcms.sqlite'
        Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'python', '-m', 'app.modules.identity.seed', $Username) $Backend
    }
    'seed-cases' {
        Assert-OfflineProfile
        $env:DATABASE_URL = 'sqlite+pysqlite:///data/idcms.sqlite'
        Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'python', '-m', 'app.modules.cases.seed') $Backend
    }
    'seed-ingestion' {
        Assert-OfflineProfile
        $env:DATABASE_URL = 'sqlite+pysqlite:///data/idcms.sqlite'
        Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'python', '-m', 'app.modules.ingestion.seed') $Backend
    }
}
