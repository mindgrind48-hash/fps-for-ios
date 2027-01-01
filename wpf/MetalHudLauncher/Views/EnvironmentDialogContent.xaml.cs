using System.Windows;
using System.Windows.Controls;
using MetalHudLauncher.Services;
using Wpf.Ui.Controls;
using Button = Wpf.Ui.Controls.Button;
using TextBlock = System.Windows.Controls.TextBlock;

namespace MetalHudLauncher.Views;

public partial class EnvironmentDialogContent : UserControl
{
    private readonly LauncherState _state;
    private readonly ContentDialog _dialog;
    private readonly List<EnvItem> _items = new();
    private bool _checking;
    private bool _installing;

    public EnvironmentDialogContent(LauncherState state, ContentDialog dialog)
    {
        _state = state;
        _dialog = dialog;
        InitializeComponent();
        Loaded += async (_, _) => await RunCheckAsync();
    }

    private void AppendLog(string line)
    {
        if (!Dispatcher.CheckAccess())
        {
            Dispatcher.BeginInvoke(new Action(() => AppendLog(line)));
            return;
        }
        LogBox.AppendText((line ?? "") + "\n");
        LogBox.ScrollToEnd();
    }

    private void SetBusy()
    {
        var busy = _checking || _installing;
        RecheckButton.IsEnabled = !busy;
        InstallAllButton.IsEnabled = !busy;
        CloseButton.IsEnabled = !_installing;
        BusyRing.Visibility = busy ? Visibility.Visible : Visibility.Collapsed;
        InstallAllButton.Content = _installing ? "Installing…" : "Install All Dependencies";
    }

    private void UpdateSummary(string? error)
    {
        if (error is not null)
        {
            SummaryBadge.Content = "Check Failed";
            SummaryBadge.Appearance = ControlAppearance.Danger;
            StatusText.Text = error;
            StatusText.SetResourceReference(TextBlock.ForegroundProperty, "SystemFillColorCriticalBrush");
            return;
        }
        if (_items.Count == 0)
        {
            SummaryBadge.Content = _checking ? "Checking…" : "Not Checked";
            SummaryBadge.Appearance = ControlAppearance.Secondary;
            StatusText.Text = _checking ? "Checking…" : "No checks have run yet.";
            StatusText.SetResourceReference(TextBlock.ForegroundProperty, "TextFillColorSecondaryBrush");
            return;
        }
        var pending = _items.Where(i => i.Ok != true).ToList();
        if (pending.Count == 0)
        {
            SummaryBadge.Content = "All Set";
            SummaryBadge.Appearance = ControlAppearance.Success;
            StatusText.Text = "Everything is ready to use.";
            StatusText.SetResourceReference(TextBlock.ForegroundProperty, "SystemFillColorSuccessBrush");
        }
        else
        {
            SummaryBadge.Content = $"{pending.Count} Missing";
            SummaryBadge.Appearance = ControlAppearance.Caution;
            StatusText.Text = $"{pending.Count} item(s) still need attention: {string.Join("、", pending.Select(i => i.Label))}";
            StatusText.SetResourceReference(TextBlock.ForegroundProperty, "SystemFillColorCautionBrush");
        }
    }

    private async Task RunCheckAsync()
    {
        if (_checking || _installing) return;
        _checking = true;
        SetBusy();
        SummaryBadge.Content = "Checking…";
        SummaryBadge.Appearance = ControlAppearance.Secondary;
        StatusText.Text = "Checking…";
        StatusText.SetResourceReference(TextBlock.ForegroundProperty, "TextFillColorSecondaryBrush");
        AppendLog("Checking the environment…");
        var result = await _state.CheckEnvironmentAsync(
            line => Dispatcher.BeginInvoke(new Action(() => AppendLog(line))));
        _items.Clear();
        _items.AddRange(result.Items);
        RenderItems();
        _checking = false;
        SetBusy();
        UpdateSummary(result.Error);
        if (result.Error is not null)
        {
            AppendLog("[Error] " + result.Error);
        }
    }

    private void RenderItems()
    {
        CheckList.Children.Clear();
        for (var i = 0; i < _items.Count; i++)
        {
            CheckList.Children.Add(BuildRow(_items[i], i == _items.Count - 1));
        }
    }

    private Border BuildRow(EnvItem item, bool last)
    {
        var grid = new Grid { MinHeight = 42 };
        grid.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
        grid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(164) });
        grid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
        grid.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });

        var ok = item.Ok;
        var icon = new SymbolIcon
        {
            Symbol = ok == true ? SymbolRegular.CheckmarkCircle24
                : ok == false ? SymbolRegular.ErrorCircle24
                : SymbolRegular.Circle24,
            FontSize = 18,
            Margin = new Thickness(12, 0, 0, 0),
            VerticalAlignment = VerticalAlignment.Center,
        };
        icon.SetResourceReference(SymbolIcon.ForegroundProperty,
            ok == true ? "SystemFillColorSuccessBrush"
                : ok == false ? "SystemFillColorCriticalBrush"
                : "TextFillColorSecondaryBrush");
        Grid.SetColumn(icon, 0);
        grid.Children.Add(icon);

        var label = new TextBlock
        {
            Text = item.Label,
            FontSize = 13,
            FontWeight = FontWeights.SemiBold,
            Margin = new Thickness(8, 0, 8, 0),
            VerticalAlignment = VerticalAlignment.Center,
            TextTrimming = TextTrimming.CharacterEllipsis,
        };
        Grid.SetColumn(label, 1);
        grid.Children.Add(label);

        var detail = new TextBlock
        {
            Text = item.Detail,
            FontSize = 12,
            Margin = new Thickness(0, 0, 8, 0),
            VerticalAlignment = VerticalAlignment.Center,
            TextTrimming = TextTrimming.CharacterEllipsis,
            ToolTip = item.Detail,
        };
        detail.SetResourceReference(TextBlock.ForegroundProperty, "TextFillColorSecondaryBrush");
        Grid.SetColumn(detail, 2);
        grid.Children.Add(detail);

        var actions = new StackPanel
        {
            Orientation = Orientation.Horizontal,
            VerticalAlignment = VerticalAlignment.Center,
            Margin = new Thickness(0, 0, 10, 0),
        };
        if (ok != true && !string.IsNullOrEmpty(item.Fix))
        {
            var fix = item.Fix;
            switch (fix)
            {
                case "browser_apple":
                    actions.Children.Add(ActionButton("Download", SymbolRegular.ArrowDownload24, false,
                        () => _state.OpenUrlAsync("apple")));
                    break;
                case "browser_python":
                    actions.Children.Add(ActionButton("Download", SymbolRegular.ArrowDownload24, false,
                        () => _state.OpenUrlAsync("python")));
                    break;
                case "apple":
                    actions.Children.Add(ActionButton("Install", SymbolRegular.ArrowDownload24, false,
                        () => StartInstallAsync("apple")));
                    actions.Children.Add(ActionButton("Download", SymbolRegular.Open24, false,
                        () => _state.OpenUrlAsync("apple")));
                    break;
                default:
                    actions.Children.Add(ActionButton(fix == "pip" ? "View" : "Install",
                        SymbolRegular.ArrowDownload24, false, () => StartInstallAsync(fix)));
                    break;
            }
        }
        Grid.SetColumn(actions, 3);
        grid.Children.Add(actions);

        var row = new Border
        {
            Child = grid,
            BorderThickness = new Thickness(0, 0, 0, last ? 0 : 1),
        };
        row.SetResourceReference(Border.BorderBrushProperty, "CardBorderBrush");
        return row;
    }

    private static Button ActionButton(string text, SymbolRegular symbol, bool primary, Func<Task> action)
    {
        var button = new Button
        {
            Content = text,
            Appearance = primary ? ControlAppearance.Primary : ControlAppearance.Secondary,
            Icon = new SymbolIcon(symbol),
            Margin = new Thickness(6, 0, 0, 0),
            Padding = new Thickness(10, 3, 10, 3),
            FontSize = 12,
            MinHeight = 28,
        };
        button.Click += async (_, _) => await action();
        return button;
    }

    private async Task StartInstallAsync(string spec)
    {
        if (_checking || _installing) return;
        _installing = true;
        SetBusy();
        AppendLog("");
        await _state.InstallAsync(spec, line => Dispatcher.BeginInvoke(new Action(() => AppendLog(line))));
        _installing = false;
        SetBusy();
        await RunCheckAsync();
    }

    private async void Recheck_Click(object sender, RoutedEventArgs e)
    {
        if (_checking || _installing) return;
        AppendLog("");
        await RunCheckAsync();
    }

    private async void InstallAll_Click(object sender, RoutedEventArgs e)
    {
        await StartInstallAsync("all");
    }

    private void Close_Click(object sender, RoutedEventArgs e)
    {
        if (_installing) return;
        _dialog.Hide();
    }
}
