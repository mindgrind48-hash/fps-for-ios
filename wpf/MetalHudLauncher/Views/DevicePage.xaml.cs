using System.Windows;
using System.Windows.Controls;
using MetalHudLauncher.Services;

namespace MetalHudLauncher.Views;

public partial class DevicePage : Page
{
    private LauncherState State => ((App)Application.Current).State;
    private MainWindow? Host => Application.Current.MainWindow as MainWindow;

    public DevicePage()
    {
        InitializeComponent();
        DataContext = State;
    }

    private async void Refresh_Click(object sender, RoutedEventArgs e)
    {
        await State.RefreshAsync();
    }

    private void GoLaunch_Click(object sender, RoutedEventArgs e)
    {
        Host?.NavigateToLaunch();
    }
}
