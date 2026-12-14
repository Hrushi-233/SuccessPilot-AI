$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$api = Start-Process -FilePath "$PWD/.venv/Scripts/python.exe" -ArgumentList '-m','uvicorn','backend.app.main:app','--host','127.0.0.1','--port','8000' -WindowStyle Hidden -PassThru
try { Push-Location frontend; npm.cmd run dev -- --port 5173 --strictPort }
finally { Pop-Location; if (!$api.HasExited) { Stop-Process -Id $api.Id } }
