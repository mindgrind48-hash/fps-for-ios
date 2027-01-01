@echo off
rem Start the Fluent 2 WPF Metal HUD launcher.
rem Prefer an existing EXE; otherwise build with the .NET SDK and then start it.
cd /d "%~dp0"

set "EXE=wpf\MetalHudLauncher\bin\Release\net8.0-windows\MetalHudLauncher.exe"
if exist "%EXE%" (
    start "" "%EXE%" %*
    exit /b
)

where dotnet >nul 2>nul
if errorlevel 1 (
    echo.
    echo The .NET SDK was not found, and the EXE does not exist: %EXE%.
    echo Install the .NET 8 SDK and run this script again, or use dotnet publish to create the output.
    echo See “Quick Start” in README.md.
    echo.
    pause
    exit /b 1
)

echo First run: building the WPF interface…
dotnet build "wpf\MetalHudLauncher\MetalHudLauncher.csproj" -c Release --nologo
if errorlevel 1 (
    echo Build failed. Review the error messages above.
    pause
    exit /b 1
)
if exist "%EXE%" (
    start "" "%EXE%" %*
    exit /b
)
echo Build output was not found. Check your .NET SDK setup.
pause
