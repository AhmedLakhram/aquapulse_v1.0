# Lance les tests du backend sur PostgreSQL (base aquapulse_test du conteneur Docker d'infra/).
#   cd backend
#   .\scripts\test-postgres.ps1
# Le mot de passe est lu dans infra/.env (jamais affiché).
$ErrorActionPreference = "Stop"
$envFile = Join-Path $PSScriptRoot "..\..\infra\.env"
if (-not (Test-Path $envFile)) { throw "infra/.env introuvable : copiez infra/.env.example en infra/.env" }
$vars = @{}
Get-Content $envFile | Where-Object { $_ -match '^\s*([A-Z_]+)=(.*)$' } | ForEach-Object { $vars[$Matches[1]] = $Matches[2] }
$port = if ($vars["POSTGRES_PORT"]) { $vars["POSTGRES_PORT"] } else { "5433" }
$env:AQUAPULSE_TEST_DATABASE_URL = "postgresql+psycopg://aquapulse:$($vars['POSTGRES_PASSWORD'])@127.0.0.1:$port/aquapulse_test"
try {
    & (Join-Path $PSScriptRoot "..\.venv\Scripts\python.exe") -m pytest @args
} finally {
    Remove-Item Env:AQUAPULSE_TEST_DATABASE_URL
}
