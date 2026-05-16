@echo off
REM Stop HireSphere local backend (ports 8001-8006, 8080)
echo Stopping HireSphere services on ports 8001-8006 and 8080...
for %%P in (8001 8002 8003 8004 8005 8006 8080) do (
  for /f "tokens=5" %%A in ('netstat -ano ^| findstr /R /C:":%%P .*LISTENING"') do (
    echo Killing PID %%A on port %%P
    taskkill /F /PID %%A >nul 2>&1
  )
)
echo Done. Now run START_WINDOWS.bat again.
