@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe python -m venv .venv
if errorlevel 1 goto erro
.venv\Scripts\python.exe -c "import fastapi,argon2,alembic,PIL,cryptography" 2>nul
if errorlevel 1 .venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto erro
if not exist frontend\dist\index.html (
  pushd frontend
  call npm ci && call npm run build
  popd
)
if not exist frontend\dist\index.html goto erro
.venv\Scripts\python.exe -m backend.start
:erro
pause
