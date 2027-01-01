using System.Windows;
using System.Windows.Controls;
using MetalHudLauncher.Services;

namespace MetalHudLauncher.Views;

public partial class GuidePage : Page
{
    private LauncherState State => ((App)Application.Current).State;
    private MainWindow? Host => Application.Current.MainWindow as MainWindow;

    public GuidePage()
    {
        InitializeComponent();
    }

    private async void Injector_Click(object sender, RoutedEventArgs e)
    {
        await State.OpenUrlAsync("injector");
    }

    private async void Env_Click(object sender, RoutedEventArgs e)
    {
        if (Host is not null) await Host.ShowEnvironmentDialogAsync();
    }
}
