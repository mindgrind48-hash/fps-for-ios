# iOS Metal HUD Launcher (Windows)

A Windows desktop launcher for starting installed iPhone/iPad apps with Apple's Metal Performance HUD enabled.

This repository imports and adapts the MIT-licensed Windows launcher from:
https://github.com/wurezhwe/iOS-MetalHUD-Launcher

The upstream source's MIT licence and copyright notice are preserved in [LICENSE](LICENSE). The WPF interface uses the MIT-licensed [WPF UI](https://github.com/lepoco/wpfui) package. The Python backend uses the separately installed `pymobiledevice3` package (see [requirements.txt](requirements.txt)).

## What it does

- Detects a USB-connected iPhone or iPad and reads installed user apps.
- Shows app names and bundle identifiers in a Windows WPF desktop interface.
- Launches a selected app through Apple's developer services with `MTL_HUD_ENABLED=1`.
- Provides device checks, logs, a demo/preview mode, and optional HUD settings.

It does **not** modify the app's IPA or game files. The HUD is enabled for that launch process only; launch the app from this desktop tool each time you want the HUD.

## Windows requirements

- Windows 10/11 x64.
- A data-capable USB cable, with the iPhone/iPad unlocked and trusted by Windows.
- Apple Devices or iTunes installed for Apple's USB device support.
- Python 3.10 or newer available as `python.exe`.
- The iPhone/iPad Developer Mode enabled and developer services available.
- Internet access for the first-time Python dependency install.

## Run it

1. Install Apple Devices from Microsoft Store or install iTunes.
2. Install Python from https://www.python.org/downloads/windows/ and enable **Add Python to PATH**.
3. Connect the iPhone/iPad by USB, unlock it, and tap **Trust This Computer** if prompted.
4. Run [START_HERE.bat](START_HERE.bat). It installs the Python dependency from `requirements.txt` if needed, then opens the desktop launcher.
5. In the app, select **Refresh**, choose the target app/game, then use **Launch with Metal HUD**.

For the first launch, Windows may need permission to install Python packages. The launcher also includes an environment-check screen.

## Build the Windows app

The GitHub Actions workflow named **Windows EXE Build** checks Python source syntax, compiles the WPF application for Windows x64 as a self-contained .NET 8 app, packages the Python backend alongside it, and uploads a ZIP artifact. The build does not need an attached iPhone.

To build locally, install the .NET 8 SDK and run:

```powershell
dotnet publish .\wpf\MetalHudLauncher\MetalHudLauncher.csproj -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true -o .\publish
Copy-Item hud_bridge.py,hud_core.py,demo_data.py,requirements.txt,START_HERE.bat,LICENSE,README.md .\publish
```

The published EXE is self-contained for .NET, but the Python backend still requires Python and `pymobiledevice3`. Install the Python dependency before launching.

To run the deeper Python self-test locally after installing dependencies, run:

```powershell
python -m pip install -r requirements.txt
python selftest.py
```

## Important compatibility notes

- Apple's Metal HUD only appears in apps that render with Metal.
- The HUD is enabled by a per-process launch environment variable. Opening the game normally from its home-screen icon will not inherit it.
- Some games use anti-cheat or anti-debugging protections and may refuse developer-service launches. This tool cannot bypass those protections.
- The upstream author reported a test on an iPad Pro M2 running iPadOS 27.2. This repository has **not** verified the specific combination of iPhone 17 Pro Max, iOS 27.3, or BGMI. Those combinations must be tested on the actual device.
- A successful Windows build proves that the desktop app compiles; it does not prove that every game will accept the launch or display the HUD.

## Source and licence

The imported application source is provided under the MIT licence, Copyright (c) 2026 wurezhwe. See [LICENSE](LICENSE) for the complete notice and terms.
