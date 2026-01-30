@echo off
REM ============================================================
REM Cranberry Talent Pipeline Runner
REM ============================================================
REM This script runs the complete talent data pipeline:
REM   1. Downloads IMDB datasets (bulk)
REM   2. Collects TMDB credits (API) - optional
REM   3. Parses existing BFD cast_data
REM   4. Integrates all sources into final tables
REM ============================================================

echo.
echo ============================================================
echo CRANBERRY TALENT PIPELINE
echo ============================================================
echo.

SET TALENT_DIR=C:\Users\RoyT6\Downloads\Talent
SET BFD_PATH=C:\Users\RoyT6\Downloads\Cranberry_BFD_V18.02.parquet

REM Check Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python not found. Please install Python 3.8+
    pause
    exit /b 1
)

REM Check dependencies
echo Checking dependencies...
pip show pandas >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing pandas...
    pip install pandas
)
pip show pyarrow >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing pyarrow...
    pip install pyarrow
)
pip show requests >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing requests...
    pip install requests
)
pip show rapidfuzz >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing rapidfuzz...
    pip install rapidfuzz
)
pip show aiohttp >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing aiohttp...
    pip install aiohttp
)

echo.
echo ============================================================
echo STEP 1: IMDB Bulk Load (Downloads ~1.5GB)
echo ============================================================
echo.
echo This will download IMDB datasets and create persons/credits tables.
echo Press Ctrl+C to skip or any key to continue...
pause >nul

cd /d %TALENT_DIR%
python imdb_bulk_loader.py --bfd "%BFD_PATH%" --output "%TALENT_DIR%"

echo.
echo ============================================================
echo STEP 2: Parse BFD Cast Data
echo ============================================================
echo.
echo This parses existing cast_data column and matches to person IDs.
echo Press any key to continue...
pause >nul

python parse_bfd_cast.py --bfd "%BFD_PATH%" --output "%TALENT_DIR%"

echo.
echo ============================================================
echo STEP 3: Integration
echo ============================================================
echo.
echo Merging all sources into final Cranberry_Persons and Cranberry_Title_Credits.
echo Press any key to continue...
pause >nul

python talent_integration.py --talent-dir "%TALENT_DIR%" --bfd "%BFD_PATH%"

echo.
echo ============================================================
echo PIPELINE COMPLETE
echo ============================================================
echo.
echo Output files:
echo   - Cranberry_Persons_V1.00.parquet
echo   - Cranberry_Title_Credits_V1.00.parquet
echo.
echo Location: %TALENT_DIR%
echo.

pause
