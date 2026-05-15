@echo off
REM HireSphere — start all services (open each in a new window)
set ROOT=%~dp0
set JWT_SECRET=hiresphere-dev-secret
cd /d %ROOT%

start "user-service" cmd /k "cd user-service && set JWT_SECRET=%JWT_SECRET%&& set PYTHONPATH=..\shared&& python app.py"
timeout /t 2 >nul
start "booking-service" cmd /k "cd booking-service && set JWT_SECRET=%JWT_SECRET%&& set PYTHONPATH=..\shared&& python app.py"
timeout /t 2 >nul
start "interview-service" cmd /k "cd interview-service && set JWT_SECRET=%JWT_SECRET%&& set PYTHONPATH=..\shared&& python app.py"
timeout /t 2 >nul
start "notification-service" cmd /k "cd notification-service && set JWT_SECRET=%JWT_SECRET%&& set PYTHONPATH=..\shared&& python app.py"
timeout /t 2 >nul
start "submission-service" cmd /k "cd submission-service && set JWT_SECRET=%JWT_SECRET%&& set PYTHONPATH=..\shared&& python app.py"
timeout /t 2 >nul
start "messaging-service" cmd /k "cd messaging-service && set JWT_SECRET=%JWT_SECRET%&& set PYTHONPATH=..\shared&& python app.py"
timeout /t 2 >nul
start "api-gateway" cmd /k "cd api-gateway && set PYTHONPATH=..\shared&& python app.py"
echo.
echo Backend started. API Gateway: http://localhost:8080/api
echo Frontend: cd frontend && npm install && npm run dev
pause
