@echo off
REM Helena AI Tutor - Safe Project Cleanup Script
REM This script removes cache files and temporary files safely

echo ============================================================
echo Helena AI Tutor - Project Cleanup
echo ============================================================
echo.
echo This script will remove:
echo   - Python __pycache__ directories
echo   - .pytest_cache directory
echo   - .pyc files
echo.
echo Files that will NOT be removed:
echo   - Source code files
echo   - Database files
echo   - Configuration files
echo   - Documentation files
echo.
pause
echo.

echo Starting cleanup...
echo.

REM Remove Python cache directories
echo [1/4] Removing Python __pycache__ directories...
for /d /r backend %%d in (__pycache__) do @if exist "%%d" (
    echo   Removing: %%d
    rd /s /q "%%d" 2>nul
)
echo   ✓ Python cache cleaned
echo.

REM Remove .pyc files
echo [2/4] Removing .pyc files...
del /s /q backend\*.pyc 2>nul
echo   ✓ .pyc files removed
echo.

REM Remove pytest cache
echo [3/4] Removing pytest cache...
if exist .pytest_cache (
    echo   Removing: .pytest_cache
    rd /s /q .pytest_cache 2>nul
    echo   ✓ Pytest cache removed
) else (
    echo   ✓ No pytest cache found
)
echo.

REM Optional: Remove database backup (only if migration successful)
echo [4/4] Database backup...
if exist backend\ai_tutor.db.backup (
    echo.
    echo   Database backup found: backend\ai_tutor.db.backup
    echo   Keep this backup until you verify everything works!
    echo.
    set /p remove_backup="Remove database backup? (y/N): "
    if /i "%remove_backup%"=="y" (
        del backend\ai_tutor.db.backup
        echo   ✓ Database backup removed
    ) else (
        echo   ✓ Database backup kept (recommended)
    )
) else (
    echo   ✓ No database backup found
)
echo.

echo ============================================================
echo Cleanup Complete!
echo ============================================================
echo.
echo Summary:
echo   ✓ Python cache directories removed
echo   ✓ .pyc files removed
echo   ✓ Pytest cache removed
echo.
echo Your project is now cleaner and more organized.
echo All source code and important files are intact.
echo.
pause
