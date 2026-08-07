@echo off
REM Cross-platform Python launcher for AI log hooks (Windows cmd.exe).
REM Prefers the project's own .venv - it's guaranteed to have python-dotenv
REM (see requirements.txt) so submit_log.py can actually read AI_LOG_SERVER /
REM AI_LOG_API_KEY from .env. A bare system Python picked up from PATH may
REM lack python-dotenv, in which case load_dotenv() silently no-ops and
REM submission is skipped with no visible error during `git push`.
REM Falls back to py -3 -> python -> python3 on PATH.
REM Exits 0 silently if no Python is found - hooks must never block the AI tool.

if exist "%~dp0..\.venv\Scripts\python.exe" (
  "%~dp0..\.venv\Scripts\python.exe" %*
  exit /b %ERRORLEVEL%
)

where py >nul 2>nul
if %ERRORLEVEL%==0 (
  py -3 %*
  exit /b %ERRORLEVEL%
)

where python >nul 2>nul
if %ERRORLEVEL%==0 (
  python %*
  exit /b %ERRORLEVEL%
)

where python3 >nul 2>nul
if %ERRORLEVEL%==0 (
  python3 %*
  exit /b %ERRORLEVEL%
)

exit /b 0
