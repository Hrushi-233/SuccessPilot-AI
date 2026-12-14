$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (!(Test-Path .venv/Scripts/python.exe)) {
    if (Get-Command uv -ErrorAction SilentlyContinue) { uv venv --python 3.12 .venv }
    else { py -3.12 -m venv .venv }
    if ($LASTEXITCODE) { throw 'Python 3.12 environment setup failed' }
}
$python = '.venv/Scripts/python.exe'
if (Get-Command uv -ErrorAction SilentlyContinue) { uv pip install --python $python -r backend/requirements-windows-py312.lock }
else { & $python -m ensurepip; & $python -m pip install -r backend/requirements-windows-py312.lock }
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
if (!(Test-Path .env)) {
    $secret = & $python -c 'import secrets; print(secrets.token_hex(32))'
    (Get-Content .env.example -Raw).Replace('JWT_SECRET=',"JWT_SECRET=$secret") | Set-Content .env -Encoding ascii
}
& $python -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Migration failed' }
& $python -m scripts.seed_database
if ($LASTEXITCODE) { throw 'Seed failed' }
Push-Location frontend
try { npm.cmd ci; if ($LASTEXITCODE) { throw 'Frontend installation failed' } } finally { Pop-Location }
Write-Host 'Create your manager account with .venv/Scripts/python -m scripts.create_user YOUR_NAME'
