@echo off
REM HireSphere — start all services (venv Python, fixed code reload)
set ROOT=%~dp0
set JWT_SECRET=hiresphere-dev-secret
cd /d %ROOT%

set PY=%ROOT%.venv\Scripts\python.exe
if not exist "%PY%" (
  echo WARNING: .venv not found. Run setup.ps1 first. Using system python.
  set PY=python
)

start "user-service" cmd /k "cd /d %ROOT%user-service && set JWT_SECRET=%JWT_SECRET%&& set PYTHONPATH=%ROOT%shared&& set FLASK_DEBUG=1&& "%PY%" app.py"
timeout /t 2 >nul
start "booking-service" cmd /k "cd /d %ROOT%booking-service && set JWT_SECRET=%JWT_SECRET%&& set PYTHONPATH=%ROOT%shared&& set FLASK_DEBUG=1&& "%PY%" app.py"
timeout /t 2 >nul
start "interview-service" cmd /k "cd /d %ROOT%interview-service && set JWT_SECRET=%JWT_SECRET%&& set PYTHONPATH=%ROOT%shared&& set FLASK_DEBUG=1&& "%PY%" app.py"
timeout /t 2 >nul
start "notification-service" cmd /k "cd /d %ROOT%notification-service && set JWT_SECRET=%JWT_SECRET%&& set PYTHONPATH=%ROOT%shared&& set FLASK_DEBUG=1&& "%PY%" app.py"
timeout /t 2 >nul
start "submission-service" cmd /k "cd /d %ROOT%submission-service && set JWT_SECRET=%JWT_SECRET%&& set PYTHONPATH=%ROOT%shared&& set FLASK_DEBUG=1&& "%PY%" app.py"
timeout /t 2 >nul
start "messaging-service" cmd /k "cd /d %ROOT%messaging-service && set JWT_SECRET=%JWT_SECRET%&& set PYTHONPATH=%ROOT%shared&& set FLASK_DEBUG=1&& "%PY%" app.py"
timeout /t 2 >nul
start "api-gateway" cmd /k "cd /d %ROOT%api-gateway && set PYTHONPATH=%ROOT%shared&& set FLASK_DEBUG=1&& "%PY%" app.py"
echo.
echo Backend started. API Gateway: http://localhost:8080/api
echo.
echo NEXT: Open a NEW terminal and run:  START_FRONTEND.bat
echo Then open in browser:  http://localhost:5173
echo.
echo If booking fails with 500: run STOP_WINDOWS.bat then START_WINDOWS.bat again.
pause
