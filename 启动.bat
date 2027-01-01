@echo off
rem 启动 WPF UI 版 Metal HUD 启动器（Fluent 2）。
rem 优先使用已构建的 exe；没有时尝试用 .NET SDK 构建后再启动。
cd /d "%~dp0"

set "EXE=wpf\MetalHudLauncher\bin\Release\net8.0-windows\MetalHudLauncher.exe"
if exist "%EXE%" (
    start "" "%EXE%" %*
    exit /b
)

where dotnet >nul 2>nul
if errorlevel 1 (
    echo.
    echo 未找到 .NET SDK，也没有已构建的 %EXE%。
    echo 请安装 .NET 8 SDK 后重新运行本脚本，或使用 dotnet publish 生成 dist。
    echo 详见 README.md 的“快速开始”。
    echo.
    pause
    exit /b 1
)

echo 首次运行：正在构建 WPF 界面……
dotnet build "wpf\MetalHudLauncher\MetalHudLauncher.csproj" -c Release --nologo
if errorlevel 1 (
    echo 构建失败，请查看上方错误信息。
    pause
    exit /b 1
)
if exist "%EXE%" (
    start "" "%EXE%" %*
    exit /b
)
echo 未找到构建产物，请检查 .NET SDK 配置。
pause
