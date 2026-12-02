Write-Host "Starting InfraLink Backend..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$PSScriptRoot\backend2\backend2\entitynet-backend'; Write-Host '--- InfraLink Backend (FastAPI) ---' -ForegroundColor Cyan; python run.py"

Write-Host "Starting InfraLink Frontend..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$PSScriptRoot'; Write-Host '--- InfraLink Frontend (Vite) ---' -ForegroundColor Cyan; npm run dev"

Write-Host "`nAll servers initiated:" -ForegroundColor Yellow
Write-Host "  Frontend:     http://localhost:5173" -ForegroundColor White
Write-Host "  Backend API:  http://localhost:8000" -ForegroundColor White
Write-Host "  Swagger Docs: http://localhost:8000/docs`n" -ForegroundColor White
