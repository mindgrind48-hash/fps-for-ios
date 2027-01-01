using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Windows;
using Wpf.Ui.Controls;

namespace MetalHudLauncher.Services;

public sealed class LauncherState : INotifyPropertyChanged
{
    private static readonly JsonSerializerOptions JsonOptions = new() { PropertyNameCaseInsensitive = true };
    private readonly bool _previewRequested;
    private bool _isLoading;
    private bool _isLaunching;
    private DeviceInfo? _device;
    private AppInfo? _selectedApp;
    private string _search = "";
    private bool _onlyGames;
    private bool _injectHud = true;
    private string _scale = "";
    private bool _killFirst = true;
    private string? _appsError;
    private string _logText = "就绪。连接 iPad 后点击「刷新」。\n缺少组件？打开「运行环境」可逐项诊断并一键安装。";
    private bool _noticeOpen;
    private string _noticeTitle = "";
    private string _noticeMessage = "";
    private InfoBarSeverity _noticeSeverity = InfoBarSeverity.Informational;

    public event PropertyChangedEventHandler? PropertyChanged;
    public event Action<string, string, bool>? ToastRequested;

    public LauncherState(bool preview)
    {
        _previewRequested = preview;
        UpdateDerived();
        UpdateEmptyState();
    }

    public ObservableCollection<AppInfo> Apps { get; } = new();
    public ObservableCollection<AppInfo> FilteredApps { get; } = new();

    public bool IsPreview { get; private set; }
    public bool IsLoading { get => _isLoading; private set { if (_isLoading == value) return; _isLoading = value; OnPropertyChanged(); } }
    public bool IsLaunching { get => _isLaunching; private set { if (_isLaunching == value) return; _isLaunching = value; OnPropertyChanged(); } }
    public bool CanLaunch => SelectedApp is not null && !IsLaunching;

    public AppInfo? SelectedApp
    {
        get => _selectedApp;
        set
        {
            if (ReferenceEquals(_selectedApp, value)) return;
            _selectedApp = value;
            OnPropertyChanged();
            OnPropertyChanged(nameof(CanLaunch));
        }
    }

    public string Search
    {
        get => _search;
        set
        {
            if (_search == value) return;
            _search = value ?? "";
            OnPropertyChanged();
            ApplyFilter();
        }
    }

    public bool OnlyGames
    {
        get => _onlyGames;
        set
        {
            if (_onlyGames == value) return;
            _onlyGames = value;
            OnPropertyChanged();
            ApplyFilter();
        }
    }

    public bool InjectHud { get => _injectHud; set { if (_injectHud == value) return; _injectHud = value; OnPropertyChanged(); } }
    public string Scale { get => _scale; set { if (_scale == value) return; _scale = value ?? ""; OnPropertyChanged(); } }
    public bool KillFirst { get => _killFirst; set { if (_killFirst == value) return; _killFirst = value; OnPropertyChanged(); } }

    public string LogText { get => _logText; private set { if (_logText == value) return; _logText = value; OnPropertyChanged(); } }

    public bool NoticeOpen { get => _noticeOpen; set { if (_noticeOpen == value) return; _noticeOpen = value; OnPropertyChanged(); } }
    public string NoticeTitle { get => _noticeTitle; private set { if (_noticeTitle == value) return; _noticeTitle = value; OnPropertyChanged(); } }
    public string NoticeMessage { get => _noticeMessage; private set { if (_noticeMessage == value) return; _noticeMessage = value; OnPropertyChanged(); } }
    public InfoBarSeverity NoticeSeverity { get => _noticeSeverity; private set { if (_noticeSeverity == value) return; _noticeSeverity = value; OnPropertyChanged(); } }

    public string DeviceName { get; private set; } = "正在检测设备…";
    public string DeviceDetail { get; private set; } = "";
    public string StatusText { get; private set; } = "未连接";
    public string StatusKind { get; private set; } = "offline";
    public string TotalAppsText { get; private set; } = "—";
    public string GameCountText { get; private set; } = "—";
    public string ConnectionText { get; private set; } = "—";
    public string CountText { get; private set; } = "";

    public bool HasEmptyState { get; private set; }
    public bool HasEmptyCta { get; private set; }
    public string EmptyTitle { get; private set; } = "";
    public string EmptyBody { get; private set; } = "";
    public string EmptyCtaText { get; private set; } = "";
    public string EmptyCtaKind { get; private set; } = "";
    public SymbolRegular EmptySymbol { get; private set; } = SymbolRegular.Tablet24;

    private void OnPropertyChanged([CallerMemberName] string? name = null)
        => PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name ?? string.Empty));

    private void NotifyAll() => OnPropertyChanged(string.Empty);

    private void RaiseToast(string title, string message, bool success)
        => ToastRequested?.Invoke(title, message, success);

    private void UpdateDerived()
    {
        var dev = _device;
        if (dev is not null)
        {
            DeviceName = string.IsNullOrWhiteSpace(dev.Name) ? "iPad" : dev.Name;
            var parts = new List<string>();
            if (!string.IsNullOrWhiteSpace(dev.Model)) parts.Add(dev.Model);
            if (!string.IsNullOrWhiteSpace(dev.Os)) parts.Add("iPadOS " + dev.Os);
            if (!string.IsNullOrWhiteSpace(dev.Connection)) parts.Add(dev.Connection);
            DeviceDetail = string.Join(" · ", parts);
        }
        else if (IsPreview)
        {
            DeviceName = "iPad Pro";
            DeviceDetail = "iPad14,3 · iPadOS 27.2 · USB";
        }
        else
        {
            DeviceName = IsLoading ? "正在检测设备…" : "未检测到设备";
            DeviceDetail = IsLoading
                ? "正在通过 USB 探测…"
                : "请插好数据线、解锁 iPad，并在弹窗中点「信任此电脑」";
        }

        StatusKind = IsPreview ? "preview" : IsLoading ? "checking" : dev is not null ? "connected" : "offline";
        StatusText = IsPreview ? "预览数据" : IsLoading ? "检测中" : dev is not null ? "已连接" : "未连接";
        TotalAppsText = dev is not null ? Apps.Count.ToString() : "—";
        GameCountText = dev is not null ? Apps.Count(a => a.Game).ToString() : "—";
        ConnectionText = dev is not null ? (string.IsNullOrWhiteSpace(dev.Connection) ? "USB" : dev.Connection) : "—";
    }

    private void ApplyFilter()
    {
        var q = Search.Trim().ToLowerInvariant();
        FilteredApps.Clear();
        foreach (var app in Apps)
        {
            if (OnlyGames && !app.Game) continue;
            if (q.Length > 0 && !($"{app.Name} {app.Bid}".ToLowerInvariant().Contains(q))) continue;
            FilteredApps.Add(app);
        }
        if (_selectedApp is not null && !FilteredApps.Contains(_selectedApp))
        {
            _selectedApp = null;
            OnPropertyChanged(nameof(SelectedApp));
            OnPropertyChanged(nameof(CanLaunch));
        }
        CountText = Apps.Count > 0 ? $"显示 {FilteredApps.Count} / {Apps.Count}" : "";
        UpdateEmptyState();
        NotifyAll();
    }

    private void UpdateEmptyState()
    {
        HasEmptyCta = false;
        EmptyCtaText = "";
        EmptyCtaKind = "";
        if (Apps.Count == 0)
        {
            HasEmptyState = true;
            if (!string.IsNullOrWhiteSpace(_appsError))
            {
                EmptySymbol = SymbolRegular.ErrorCircle24;
                EmptyTitle = "无法读取应用列表";
                EmptyBody = _appsError;
                EmptyCtaText = "打开运行环境";
                EmptyCtaKind = "env";
                HasEmptyCta = true;
            }
            else if (IsLoading)
            {
                EmptySymbol = SymbolRegular.ArrowClockwise24;
                EmptyTitle = "正在检测设备…";
                EmptyBody = "正在通过 USB 探测 iPad 并读取已安装应用。";
            }
            else if (_device is null)
            {
                EmptySymbol = SymbolRegular.Tablet24;
                EmptyTitle = "未检测到 iPad";
                EmptyBody = "请插好能传数据的数据线、解锁 iPad，并在弹窗中点「信任此电脑」，然后点击刷新。";
                EmptyCtaText = "重新检测";
                EmptyCtaKind = "refresh";
                HasEmptyCta = true;
            }
            else
            {
                EmptySymbol = SymbolRegular.Tablet24;
                EmptyTitle = "没有读取到应用";
                EmptyBody = "设备已连接，但没有返回已安装应用。可以刷新重试，或打开运行环境检查。";
                EmptyCtaText = "重新检测";
                EmptyCtaKind = "refresh";
                HasEmptyCta = true;
            }
        }
        else if (FilteredApps.Count == 0)
        {
            HasEmptyState = true;
            EmptySymbol = SymbolRegular.Search24;
            EmptyTitle = "没有匹配的应用";
            EmptyBody = "换个关键词，或取消「只看游戏」筛选。";
            EmptyCtaText = "清除筛选";
            EmptyCtaKind = "clear";
            HasEmptyCta = true;
        }
        else
        {
            HasEmptyState = false;
            EmptySymbol = SymbolRegular.Tablet24;
            EmptyTitle = "";
            EmptyBody = "";
        }
    }

    public async Task RefreshAsync()
    {
        if (IsLoading) return;
        IsLoading = true;
        NoticeOpen = false;
        UpdateDerived();
        UpdateEmptyState();
        NotifyAll();

        var args = new List<string> { "refresh" };
        if (_previewRequested) args.Add("--preview");
        BridgeRunResult res;
        try
        {
            res = await PythonBridge.RunAsync(args, AppendLog);
        }
        catch (Exception ex)
        {
            res = new BridgeRunResult(false, null, ex.Message, -1);
        }

        if (!res.Ok || res.Result is null)
        {
            string? backendError = null;
            if (res.Result is { } errorResult && errorResult.TryGetProperty("error", out var ep))
            {
                backendError = ep.GetString();
            }
            _device = null;
            Apps.Clear();
            _appsError = !string.IsNullOrWhiteSpace(backendError)
                ? backendError
                : !string.IsNullOrWhiteSpace(res.Stderr)
                    ? res.Stderr.Trim()
                    : "无法调用 Python 后端。请确认已安装 Python 并运行 pip install -r requirements.txt。";
            AppendLog("[错误] " + _appsError);
            IsLoading = false;
            UpdateDerived();
            ApplyFilter();
            RaiseToast("刷新失败", "无法读取设备状态，请查看活动日志。", false);
            return;
        }

        RefreshDto? dto;
        try
        {
            dto = res.Result.Value.Deserialize<RefreshDto>(JsonOptions);
        }
        catch (Exception ex)
        {
            dto = null;
            AppendLog("[错误] 无法解析后端结果：" + ex.Message);
        }
        if (dto is null)
        {
            _device = null;
            Apps.Clear();
            _appsError = "后端返回了无法解析的数据，请查看活动日志。";
            IsLoading = false;
            UpdateDerived();
            ApplyFilter();
            RaiseToast("刷新失败", _appsError, false);
            return;
        }

        IsPreview = dto.Preview;
        _device = dto.Device;
        _appsError = dto.AppsError;
        if (!string.IsNullOrWhiteSpace(dto.Error))
        {
            AppendLog("[错误] " + dto.Error);
        }
        Apps.Clear();
        foreach (var app in dto.Apps ?? new List<AppInfo>())
        {
            Apps.Add(app);
        }
        IsLoading = false;
        UpdateDerived();
        ApplyFilter();
        if (IsPreview && Apps.Count > 0 && SelectedApp is null)
        {
            var pick = FilteredApps.FirstOrDefault(a => a.Bid == "com.mojang.minecraftpe")
                       ?? FilteredApps.FirstOrDefault();
            if (pick is not null)
            {
                SelectedApp = pick;
            }
        }
        NotifyAll();
    }

    public void ClearFilters()
    {
        _search = "";
        _onlyGames = false;
        OnPropertyChanged(nameof(Search));
        OnPropertyChanged(nameof(OnlyGames));
        ApplyFilter();
    }

    public void AppendLog(string line)
    {
        var dispatcher = Application.Current?.Dispatcher;
        if (dispatcher is not null && !dispatcher.CheckAccess())
        {
            dispatcher.BeginInvoke(new Action(() => AppendLog(line)));
            return;
        }
        LogText = LogText + (line ?? "") + "\n";
    }

    public void ClearLog()
    {
        LogText = "日志已清空。\n";
    }

    public async Task LaunchAsync(AppInfo app)
    {
        if (IsLaunching || app is null) return;
        IsLaunching = true;
        NoticeOpen = false;
        OnPropertyChanged(nameof(IsLaunching));
        OnPropertyChanged(nameof(CanLaunch));

        var payload = JsonSerializer.Serialize(new Dictionary<string, object?>
        {
            ["bundle_id"] = app.Bid,
            ["inject"] = InjectHud,
            ["scale"] = string.IsNullOrWhiteSpace(Scale) ? null : Scale.Trim(),
            ["kill_first"] = KillFirst,
        });
        BridgeRunResult res;
        try
        {
            res = await PythonBridge.RunAsync(new[] { "launch", payload }, AppendLog);
        }
        catch (Exception ex)
        {
            res = new BridgeRunResult(false, null, ex.Message, -1);
        }

        var ok = false;
        var message = "";
        if (res.Ok && res.Result is { } r)
        {
            try
            {
                var dto = r.Deserialize<LaunchDto>(JsonOptions);
                ok = dto?.Ok ?? false;
                message = dto?.Message ?? "";
            }
            catch
            {
                ok = false;
            }
        }
        if (!ok && string.IsNullOrWhiteSpace(message))
        {
            message = !string.IsNullOrWhiteSpace(res.Stderr) ? res.Stderr.Trim() : "启动失败，请查看活动日志。";
        }
        if (!string.IsNullOrWhiteSpace(res.Stderr) && res.Ok)
        {
            AppendLog("[错误] " + res.Stderr.Trim());
        }

        IsLaunching = false;
        NoticeTitle = ok ? $"已启动 {app.Name}" : "启动失败";
        NoticeMessage = ok
            ? (InjectHud ? "现在看 iPad 屏幕右上角，应出现 FPS 面板。" : "本次未注入 HUD，作为对照组启动。")
            : message.Replace("\n", " ");
        NoticeSeverity = ok ? InfoBarSeverity.Success : InfoBarSeverity.Error;
        NoticeOpen = true;
        OnPropertyChanged(nameof(IsLaunching));
        OnPropertyChanged(nameof(CanLaunch));
        RaiseToast(NoticeTitle, NoticeMessage, ok);
    }

    public async Task<EnvironmentCheckResult> CheckEnvironmentAsync(Action<string>? onLog = null)
    {
        var log = onLog ?? AppendLog;
        BridgeRunResult res;
        try
        {
            res = await PythonBridge.RunAsync(new[] { "check" }, log);
        }
        catch (Exception ex)
        {
            return new EnvironmentCheckResult(new List<EnvItem>(), ex.Message);
        }
        if (!res.Ok || res.Result is null)
        {
            var err = !string.IsNullOrWhiteSpace(res.Stderr) ? res.Stderr.Trim() : "检查失败";
            return new EnvironmentCheckResult(new List<EnvItem>(), err);
        }
        CheckDto? dto;
        try
        {
            dto = res.Result.Value.Deserialize<CheckDto>(JsonOptions);
        }
        catch (Exception ex)
        {
            return new EnvironmentCheckResult(new List<EnvItem>(), ex.Message);
        }
        if (dto is null || !dto.Ok)
        {
            return new EnvironmentCheckResult(new List<EnvItem>(), dto?.Error ?? "检查失败");
        }
        return new EnvironmentCheckResult(dto.Items ?? new List<EnvItem>(), null);
    }

    public async Task<bool> InstallAsync(string spec, Action<string>? onLog = null)
    {
        var log = onLog ?? AppendLog;
        var args = spec == "all"
            ? new[] { "installall" }
            : new[] { "installfix", spec };
        BridgeRunResult res;
        try
        {
            res = await PythonBridge.RunAsync(args, log);
        }
        catch (Exception ex)
        {
            log("[错误] " + ex.Message);
            return false;
        }
        if (!res.Ok || res.Result is null)
        {
            var err = !string.IsNullOrWhiteSpace(res.Stderr) ? res.Stderr.Trim() : "安装任务失败";
            log("[错误] " + err);
            return false;
        }
        try
        {
            var dto = res.Result.Value.Deserialize<InstallDto>(JsonOptions);
            if (dto is null || !dto.Ok)
            {
                log("[错误] " + (dto?.Error ?? "安装任务失败"));
                return false;
            }
            return true;
        }
        catch (Exception ex)
        {
            log("[错误] 无法解析安装结果：" + ex.Message);
            return false;
        }
    }

    public async Task OpenUrlAsync(string kind)
    {
        try
        {
            var res = await PythonBridge.RunAsync(new[] { "openurl", kind }, null);
            var ok = res.Ok && res.Result is { } r
                     && (!r.TryGetProperty("ok", out var okProp) || okProp.ValueKind == JsonValueKind.True);
            if (!ok)
            {
                RaiseToast("无法打开链接", "请检查默认浏览器与网络后重试。", false);
            }
        }
        catch (Exception ex)
        {
            RaiseToast("无法打开链接", ex.Message, false);
        }
    }

    private sealed class RefreshDto
    {
        [JsonPropertyName("ok")] public bool Ok { get; set; }
        [JsonPropertyName("preview")] public bool Preview { get; set; }
        [JsonPropertyName("device")] public DeviceInfo? Device { get; set; }
        [JsonPropertyName("apps")] public List<AppInfo>? Apps { get; set; }
        [JsonPropertyName("apps_error")] public string? AppsError { get; set; }
        [JsonPropertyName("error")] public string? Error { get; set; }
    }

    private sealed class LaunchDto
    {
        [JsonPropertyName("ok")] public bool Ok { get; set; }
        [JsonPropertyName("message")] public string? Message { get; set; }
        [JsonPropertyName("inject")] public bool Inject { get; set; }
    }

    private sealed class CheckDto
    {
        [JsonPropertyName("ok")] public bool Ok { get; set; }
        [JsonPropertyName("items")] public List<EnvItem>? Items { get; set; }
        [JsonPropertyName("error")] public string? Error { get; set; }
    }

    private sealed class InstallDto
    {
        [JsonPropertyName("ok")] public bool Ok { get; set; }
        [JsonPropertyName("installed")] public List<string>? Installed { get; set; }
        [JsonPropertyName("failed")] public List<string>? Failed { get; set; }
        [JsonPropertyName("error")] public string? Error { get; set; }
    }
}
