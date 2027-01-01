using System.ComponentModel;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using MetalHudLauncher.Services;
using MetalHudLauncher.Views;
using Wpf.Ui;
using Wpf.Ui.Appearance;
using Wpf.Ui.Controls;
using Border = System.Windows.Controls.Border;
using Button = Wpf.Ui.Controls.Button;
using FontWeights = System.Windows.FontWeights;
using Grid = System.Windows.Controls.Grid;
using HorizontalAlignment = System.Windows.HorizontalAlignment;
using StackPanel = System.Windows.Controls.StackPanel;
using TextBlock = System.Windows.Controls.TextBlock;
using Thickness = System.Windows.Thickness;
using VerticalAlignment = System.Windows.VerticalAlignment;

namespace MetalHudLauncher;

public partial class MainWindow : FluentWindow
{
    private readonly LauncherState _state;
    private readonly AppSettings _settings;
    private readonly SnackbarService _snackbar = new();
    private bool _started;
    private bool _envOpen;
    private bool _launchOpen;

    public MainWindow(LauncherState state, AppSettings settings)
    {
        _state = state;
        _settings = settings;
        InitializeComponent();
        DataContext = _state;
        _snackbar.SetSnackbarPresenter(SnackbarPresenter);
        _state.PropertyChanged += State_PropertyChanged;
        _state.ToastRequested += OnToastRequested;
        Loaded += MainWindow_Loaded;
        UpdateThemeButton();
        UpdateSideStatus();
    }

    private async void MainWindow_Loaded(object sender, RoutedEventArgs e)
    {
        if (_started) return;
        _started = true;
        RootNavigation.Navigate(typeof(LaunchPage));
        await _state.RefreshAsync();
    }

    public void ShowToast(string title, string message, bool success)
    {
        _snackbar.Show(
            title,
            message,
            success ? ControlAppearance.Success : ControlAppearance.Danger,
            new SymbolIcon(success ? SymbolRegular.CheckmarkCircle24 : SymbolRegular.ErrorCircle24),
            TimeSpan.FromSeconds(2.8));
    }

    private void OnToastRequested(string title, string message, bool success)
    {
        if (!Dispatcher.CheckAccess())
        {
            Dispatcher.BeginInvoke(new Action(() => ShowToast(title, message, success)));
            return;
        }
        ShowToast(title, message, success);
    }

    public void NavigateToLaunch()
    {
        RootNavigation.Navigate(typeof(LaunchPage));
    }

    public Task ShowEnvironmentDialogAsync()
    {
        if (_envOpen)
        {
            return Task.CompletedTask;
        }
        _envOpen = true;
        var dialog = new ContentDialog(RootContentDialog)
        {
            Title = "Environment",
            IsFooterVisible = false,
            CloseButtonText = "",
        };
        dialog.Closed += (_, _) => _envOpen = false;
        dialog.Content = new EnvironmentDialogContent(_state, dialog);
        _ = dialog.ShowAsync();
        return Task.CompletedTask;
    }

    public async Task ShowLaunchConfirmAsync(AppInfo app)
    {
        if (_launchOpen || _state.IsLaunching) return;
        if (_state.IsPreview)
        {
            ShowToast("Preview Mode", "You are viewing sample data. No app will actually be launched.", false);
            return;
        }
        _launchOpen = true;
        try
        {
            var dialog = new ContentDialog(RootContentDialog)
            {
                Title = "Confirm Launch",
                Content = BuildLaunchContent(app),
                PrimaryButtonText = "Launch App",
                CloseButtonText = "Cancel",
                DefaultButton = ContentDialogButton.Primary,
            };
            var result = await dialog.ShowAsync();
            if (result == ContentDialogResult.Primary)
            {
                await _state.LaunchAsync(app);
            }
        }
        finally
        {
            _launchOpen = false;
        }
    }

    private StackPanel BuildLaunchContent(AppInfo app)
    {
        var root = new StackPanel { MaxWidth = 440, Margin = new Thickness(0, 6, 0, 4) };

        var header = new Grid();
        header.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
        header.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });

        var tileText = new TextBlock
        {
            Text = app.Initial,
            FontSize = 18,
            FontWeight = FontWeights.SemiBold,
            HorizontalAlignment = HorizontalAlignment.Center,
            VerticalAlignment = VerticalAlignment.Center,
        };
        tileText.SetResourceReference(TextBlock.ForegroundProperty, "AccentTextFillColorPrimaryBrush");
        var tile = new Border
        {
            Width = 42,
            Height = 42,
            CornerRadius = new CornerRadius(10),
            Child = tileText,
        };
        tile.SetResourceReference(Border.BackgroundProperty, "SystemFillColorAttentionBackgroundBrush");

        var titlePanel = new StackPanel
        {
            Margin = new Thickness(12, 0, 0, 0),
            VerticalAlignment = VerticalAlignment.Center,
        };
        titlePanel.Children.Add(new TextBlock
        {
            Text = app.Name,
            FontSize = 16,
            FontWeight = FontWeights.SemiBold,
            TextTrimming = TextTrimming.CharacterEllipsis,
        });
        var bidText = new TextBlock
        {
            Text = app.Bid,
            FontFamily = new FontFamily("Cascadia Mono, Consolas"),
            FontSize = 11.5,
            Margin = new Thickness(0, 1, 0, 0),
            TextWrapping = TextWrapping.Wrap,
        };
        bidText.SetResourceReference(TextBlock.ForegroundProperty, "TextFillColorSecondaryBrush");
        titlePanel.Children.Add(bidText);
        Grid.SetColumn(titlePanel, 1);
        header.Children.Add(tile);
        header.Children.Add(titlePanel);
        root.Children.Add(header);

        var metaPanel = new StackPanel();
        var mode = _state.InjectHud ? "Inject MTL_HUD_ENABLED=1" : "Disabled (comparison run)";
        if (!string.IsNullOrWhiteSpace(_state.Scale))
        {
            mode += $" · Scale {_state.Scale.Trim()}";
        }
        AddMetaRow(metaPanel, "Launch Mode", mode);
        AddMetaRow(metaPanel, "Existing App", _state.KillFirst ? "Close before launch" : "Leave running");
        AddMetaRow(metaPanel, "Target Device", $"{_state.DeviceName} · {_state.ConnectionText}");
        var metaBorder = new Border
        {
            Margin = new Thickness(0, 12, 0, 0),
            Padding = new Thickness(4, 12, 12, 2),
            CornerRadius = new CornerRadius(8),
            BorderThickness = new Thickness(1),
            Child = metaPanel,
        };
        metaBorder.SetResourceReference(Border.BackgroundProperty, "SubtleFillColorSecondaryBrush");
        metaBorder.SetResourceReference(Border.BorderBrushProperty, "CardBorderBrush");
        root.Children.Add(metaBorder);

        root.Children.Add(new InfoBar
        {
            Margin = new Thickness(0, 12, 0, 0),
            IsOpen = true,
            IsClosable = false,
            Severity = InfoBarSeverity.Informational,
            Title = "What Happens After Launch?",
            Message = "The HUD should appear in the upper-right corner of your iPad screen. It appears only when the app is launched through this tool; launching from the iPad Home Screen will not enable it.",
        });
        return root;
    }

    private static void AddMetaRow(StackPanel parent, string label, string value)
    {
        var grid = new Grid { Margin = new Thickness(0, 0, 0, 10) };
        grid.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
        grid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
        var labelText = new TextBlock
        {
            Text = label,
            FontSize = 12.5,
            Margin = new Thickness(0, 0, 16, 0),
        };
        labelText.SetResourceReference(TextBlock.ForegroundProperty, "TextFillColorSecondaryBrush");
        var valueText = new TextBlock
        {
            Text = value,
            FontSize = 12.5,
            TextAlignment = TextAlignment.Right,
            TextWrapping = TextWrapping.Wrap,
        };
        Grid.SetColumn(labelText, 0);
        Grid.SetColumn(valueText, 1);
        grid.Children.Add(labelText);
        grid.Children.Add(valueText);
        parent.Children.Add(grid);
    }

    private void State_PropertyChanged(object? sender, PropertyChangedEventArgs e)
    {
        if (string.IsNullOrEmpty(e.PropertyName)
            || e.PropertyName == nameof(LauncherState.StatusKind)
            || e.PropertyName == nameof(LauncherState.IsPreview))
        {
            if (!Dispatcher.CheckAccess())
            {
                Dispatcher.BeginInvoke(new Action(UpdateSideStatus));
            }
            else
            {
                UpdateSideStatus();
            }
        }
    }

    private void UpdateSideStatus()
    {
        var key = _state.StatusKind switch
        {
            "connected" => "SystemFillColorSuccessBrush",
            "preview" => "AccentFillColorDefaultBrush",
            "checking" => "SystemFillColorCautionBrush",
            _ => "SystemFillColorCriticalBrush",
        };
        SideStatusDot.SetResourceReference(System.Windows.Shapes.Shape.FillProperty, key);
    }

    private void UpdateThemeButton()
    {
        var isDark = ApplicationThemeManager.GetAppTheme() == ApplicationTheme.Dark;
        ThemeButton.Content = isDark ? "Switch to Light Mode" : "Switch to Dark Mode";
        ThemeButton.Icon = new SymbolIcon(isDark ? SymbolRegular.WeatherSunny24 : SymbolRegular.WeatherMoon24);
    }

    private async void Env_Click(object sender, RoutedEventArgs e)
    {
        await ShowEnvironmentDialogAsync();
    }

    private async void Injector_Click(object sender, RoutedEventArgs e)
    {
        await _state.OpenUrlAsync("injector");
    }

    private void Theme_Click(object sender, RoutedEventArgs e)
    {
        var isDark = ApplicationThemeManager.GetAppTheme() == ApplicationTheme.Dark;
        var next = isDark ? ApplicationTheme.Light : ApplicationTheme.Dark;
        ApplicationThemeManager.Apply(next, WindowBackdropType.Mica, true);
        _settings.Theme = next == ApplicationTheme.Dark ? "dark" : "light";
        _settings.Save();
        UpdateThemeButton();
    }
}
