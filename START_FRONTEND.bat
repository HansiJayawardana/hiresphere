@echo off
REM HireSphere React UI — run in a NEW terminal (backend must already be running)
cd /d "%~dp0frontend"
if not exist package.json (
  echo ERROR: frontend folder not found. Run from hiresphere project root.
  pause
  exit /b 1
)
echo Installing frontend dependencies (first time may take a few minutes)...
call npm install
if errorlevel 1 (
  echo npm install failed.
  pause
  exit /b 1
)
echo.
echo Starting Vite dev server...
echo Open in browser: http://localhost:5173
echo.
call npm run dev
pause
