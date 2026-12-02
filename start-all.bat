@echo off
echo Starting InfraLink Backend and Frontend...
start "InfraLink Backend" cmd /k "cd backend2\backend2\entitynet-backend && python run.py"
start "InfraLink Frontend" cmd /k "npm run dev"
echo.
echo Both servers launched in separate windows!
echo - Frontend:     http://localhost:5173
echo - Backend API:  http://localhost:8000
echo - Swagger Docs: http://localhost:8000/docs
echo.
