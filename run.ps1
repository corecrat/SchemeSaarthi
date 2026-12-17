$pythonPath = "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe"

if (Test-Path $pythonPath) {
    Write-Host "Starting SchemeSaarthi AI on http://localhost:8000/app ..." -ForegroundColor Cyan
    & $pythonPath -m uvicorn main:app --reload --port 8000
} else {
    Write-Host "Using default python executable..." -ForegroundColor Yellow
    python -m uvicorn main:app --reload --port 8000
}
