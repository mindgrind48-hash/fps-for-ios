using System.ComponentModel;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Threading;
using MetalHudLauncher.Services;

namespace MetalHudLauncher.Views;

public partial class LaunchPage : Page
{
    private bool _syncingSelection;

    private LauncherState State => ((App)Application.Current).State;
    private MainWindow? Host => Application.Current.MainWindow as MainWindow;

    public LaunchPage()
    {
        InitializeComponent();
        DataContext = State;
        State.PropertyChanged += State_PropertyChanged;
        Loaded += LaunchPage_Loaded;
        Unloaded += LaunchPage_Unloaded;
    }

    private void LaunchPage_Loaded(object sender, RoutedEventArgs e)
    {
        if (Host is not null)
        {
            Host.SizeChanged -= Host_SizeChanged;
            Host.SizeChanged += Host_SizeChanged;
            Host.RootNavigation.SizeChanged -= Host_SizeChanged;
            Host.RootNavigation.SizeChanged += Host_SizeChanged;
        }
        UpdateLayoutHeight();
        SyncSelection();
        Dispatcher.BeginInvoke(new Action(() =>
        {
            SyncSelection();
            ScrollLog();
        }), DispatcherPriority.Background);
    }

    private void LaunchPage_Unloaded(object sender, RoutedEventArgs e)
    {
        if (Host is not null)
        {
            Host.SizeChanged -= Host_SizeChanged;
            Host.RootNavigation.SizeChanged -= Host_SizeChanged;
        }
    }

    private void Host_SizeChanged(object sender, SizeChangedEventArgs e)
    {
        UpdateLayoutHeight();
    }

    private void UpdateLayoutHeight()
    {
        try
        {
            if (Host is not null && Host.RootNavigation.ActualHeight > 100)
            {
                RootGrid.Height = Host.RootNavigation.ActualHeight;
            }
        }
        catch
        {
            // Ignore until the layout is ready.
        }
    }

    private void State_PropertyChanged(object? sender, PropertyChangedEventArgs e)
    {
        var all = string.IsNullOrEmpty(e.PropertyName);
        if (all || e.PropertyName == nameof(LauncherState.SelectedApp))
        {
            Dispatcher.BeginInvoke(new Action(SyncSelection), DispatcherPriority.Background);
        }
        if (all || e.PropertyName == nameof(LauncherState.LogText))
        {
            Dispatcher.BeginInvoke(new Action(ScrollLog), DispatcherPriority.Background);
        }
    }

    private void SyncSelection()
    {
        try
        {
            if (AppsList is null) return;
            var target = State.SelectedApp;
            _syncingSelection = true;
            if (target is not null && State.FilteredApps.Contains(target))
            {
                if (!ReferenceEquals(AppsList.SelectedItem, target))
                {
                    AppsList.SelectedItem = target;
                }
                AppsList.ScrollIntoView(target);
            }
            else if (target is null && AppsList.SelectedItem is not null)
            {
                AppsList.SelectedItem = null;
            }
        }
        catch
        {
            // Ignore until the page template has been applied.
        }
        finally
        {
            _syncingSelection = false;
        }
    }

    private void AppsList_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (_syncingSelection) return;
        State.SelectedApp = AppsList.SelectedItem as AppInfo;
    }

    private void ScrollLog()
    {
        try
        {
            LogBox.ScrollToEnd();
        }
        catch
        {
            // Ignore until the page has loaded.
        }
    }

    private async void Refresh_Click(object sender, RoutedEventArgs e)
    {
        await State.RefreshAsync();
    }

    private async void EmptyCta_Click(object sender, RoutedEventArgs e)
    {
        switch (State.EmptyCtaKind)
        {
            case "refresh":
                await State.RefreshAsync();
                break;
            case "env":
                if (Host is not null) await Host.ShowEnvironmentDialogAsync();
                break;
            case "clear":
                State.ClearFilters();
                break;
        }
    }

    private async void Launch_Click(object sender, RoutedEventArgs e)
    {
        await TryLaunchAsync(State.SelectedApp);
    }

    private async Task TryLaunchAsync(AppInfo? app)
    {
        if (app is null) return;
        if (State.IsPreview)
        {
            Host?.ShowToast("Preview Mode", "You are viewing sample data. No app will actually be launched.", false);
            return;
        }
        if (Host is not null)
        {
            await Host.ShowLaunchConfirmAsync(app);
        }
    }

    private async void AppsList_MouseDoubleClick(object sender, MouseButtonEventArgs e)
    {
        if (e.OriginalSource is DependencyObject source
            && ItemsControl.ContainerFromElement(AppsList, source) is null)
        {
            return;
        }
        if (AppsList.SelectedItem is AppInfo app)
        {
            await TryLaunchAsync(app);
        }
    }

    private async void AppsList_KeyDown(object sender, KeyEventArgs e)
    {
        if (e.Key == Key.Enter)
        {
            await TryLaunchAsync(AppsList.SelectedItem as AppInfo);
            e.Handled = true;
        }
        else if (e.Key == Key.F && Keyboard.Modifiers == ModifierKeys.Control)
        {
            SearchBox.Focus();
            SearchBox.SelectAll();
            e.Handled = true;
        }
    }

    private void ClearLog_Click(object sender, RoutedEventArgs e)
    {
        State.ClearLog();
    }
}
