using System.Windows;
using MetalHudLauncher.Services;
using Wpf.Ui.Appearance;
using Wpf.Ui.Controls;

namespace MetalHudLauncher;

public partial class App : Application
{
    public LauncherState State { get; private set; } = null!;
    public AppSettings Settings { get; private set; } = null!;

    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);

        Settings = AppSettings.Load();
        ApplicationTheme theme;
        if (Settings.Theme == "dark")
        {
            theme = ApplicationTheme.Dark;
        }
        else if (Settings.Theme == "light")
        {
            theme = ApplicationTheme.Light;
        }
        else
        {
            var systemTheme = ApplicationThemeManager.GetSystemTheme();
            theme = systemTheme == SystemTheme.Dark ? ApplicationTheme.Dark : ApplicationTheme.Light;
        }
        if (theme == ApplicationTheme.Unknown)
        {
            theme = ApplicationTheme.Light;
        }
        ApplicationThemeManager.Apply(theme, WindowBackdropType.Mica, true);

        var preview = e.Args.Any(a => string.Equals(a, "--preview", StringComparison.OrdinalIgnoreCase));
        State = new LauncherState(preview);
        var window = new MainWindow(State, Settings);
        MainWindow = window;
        window.Show();
    }
}
