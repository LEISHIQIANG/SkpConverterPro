@echo off
setlocal enabledelayedexpansion

echo [1/4] Cleaning up previous builds...
taskkill /F /IM SkpConverterPro.exe /T 2>nul
taskkill /F /IM SkpConverterPro_Setup.exe /T 2>nul
timeout /t 1 /nobreak >nul

if exist "release\SkpConverterPro_Setup.exe" (
    echo Deleting existing installer...
    del /f /q "release\SkpConverterPro_Setup.exe"
    if exist "release\SkpConverterPro_Setup.exe" (
        echo Error: Cannot delete release\SkpConverterPro_Setup.exe. Is it still running?
        pause
        exit /b 1
    )
)

if exist build_core rd /s /q build_core
if exist *.dist rd /s /q *.dist
if exist *.build rd /s /q *.build

echo.
echo [2/4] Building Core Component (UI-less)...
rem Build SkpConverterPro.py as standalone folder
call python -m nuitka --standalone --mingw64 --show-progress ^
    --windows-console-mode=disable ^
    --output-dir=build_core ^
    --output-filename=SkpConverterPro.exe ^
    --no-pyi-file ^
    --plugin-enable=tk-inter ^
    --plugin-enable=anti-bloat ^
    --nofollow-import-to=unittest ^
    --nofollow-import-to=pydoc ^
    SkpConverterPro.py

if errorlevel 1 (
    echo Error: Core build failed!
    pause
    exit /b 1
)

echo.
echo [3/4] Staging dependencies...
set "SDK_BIN=SDK_WIN_x64_2026-1-185\binaries\sketchup\x64"
set "CORE_DIST=build_core\SkpConverterPro.dist"
set "PAYLOAD_DIR=Payload"

if exist "%PAYLOAD_DIR%" rd /s /q "%PAYLOAD_DIR%"
mkdir "%PAYLOAD_DIR%"

if not exist "%SDK_BIN%\SketchUpAPI.dll" (
    echo Error: SDK DLLs not found at %SDK_BIN%
    pause
    exit /b 1
)

echo Copying Core files to Payload...
xcopy /E /I /Y "%CORE_DIST%" "%PAYLOAD_DIR%"

echo Copying dependencies to Payload...
copy /y "%SDK_BIN%\SketchUpAPI.dll" "%PAYLOAD_DIR%\"
copy /y "%SDK_BIN%\SketchUpCommonPreferences.dll" "%PAYLOAD_DIR%\"
if exist sketchup.ico copy /y sketchup.ico "%PAYLOAD_DIR%\"

echo Copying VC++ Runtime DLLs to Payload (for systems without VC++ Redistributable)...
rem These DLLs are required by SketchUpAPI.dll
if exist "C:\Windows\System32\msvcp140.dll" (
    copy /y "C:\Windows\System32\msvcp140.dll" "%PAYLOAD_DIR%\"
) else (
    echo Warning: msvcp140.dll not found in System32
)
if exist "C:\Windows\System32\msvcp140_codecvt_ids.dll" (
    copy /y "C:\Windows\System32\msvcp140_codecvt_ids.dll" "%PAYLOAD_DIR%\"
) else (
    echo Warning: msvcp140_codecvt_ids.dll not found in System32
)
rem Also copy vcruntime if not already present (Nuitka may have included it, but ensure it's there)
if not exist "%PAYLOAD_DIR%\vcruntime140.dll" (
    if exist "C:\Windows\System32\vcruntime140.dll" copy /y "C:\Windows\System32\vcruntime140.dll" "%PAYLOAD_DIR%\"
)
if not exist "%PAYLOAD_DIR%\vcruntime140_1.dll" (
    if exist "C:\Windows\System32\vcruntime140_1.dll" copy /y "C:\Windows\System32\vcruntime140_1.dll" "%PAYLOAD_DIR%\"
)

if not exist "%PAYLOAD_DIR%\SkpConverterPro.exe" (
    echo Error: Payload preparation failed. SkpConverterPro.exe missing.
    pause
    exit /b 1
)

echo.
echo Creating Core.zip from Payload...
if exist Core.zip del Core.zip
powershell -Command "Compress-Archive -Path '%PAYLOAD_DIR%\*' -DestinationPath 'Core.zip' -Force"

if not exist Core.zip (
    echo Error: Core.zip creation failed.
    pause
    exit /b 1
)

echo.
echo [4/4] Building Installer (Onefile)...
rem Build Setup.py as onefile, embedding the Core.zip
call python -m nuitka --onefile --mingw64 --show-progress ^
    --windows-console-mode=disable ^
    --plugin-enable=tk-inter ^
    --plugin-enable=anti-bloat ^
    --windows-uac-admin ^
    --windows-icon-from-ico=sketchup.ico ^
    --include-data-file=sketchup.ico=sketchup.ico ^
    --include-data-file=Core.zip=Core.zip ^
    --nofollow-import-to=unittest ^
    --nofollow-import-to=pydoc ^
    --output-dir=release ^
    --output-filename=SkpConverterPro_Setup.exe ^
    --no-pyi-file ^
    Setup.py
