$ErrorActionPreference = 'Stop'

function Invoke-Checked {
    param([Parameter(Mandatory)][scriptblock]$Command)
    & $Command
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code ${LASTEXITCODE}: $Command"
    }
}

$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
Set-Location -LiteralPath $projectRoot

Invoke-Checked {
    python -m py_compile `
        .\scripts\prepare_imdb_subset.py `
        .\scripts\profile_imdb_raw.py `
        .\scripts\render_charts.py `
        .\scripts\make_test_fixture.py `
        .\scripts\setup_metabase.py
}

Invoke-Checked { docker compose config --quiet }

Invoke-Checked {
    docker compose exec -T postgres `
        psql -v ON_ERROR_STOP=1 -U postgres -d movie_analytics `
        -f /sql/99_validation.sql
}

Write-Host 'Static and database validation completed successfully.'
