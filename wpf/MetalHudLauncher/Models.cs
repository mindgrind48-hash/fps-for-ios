using System.Text.Json.Serialization;

namespace MetalHudLauncher;

public sealed class DeviceInfo
{
    [JsonPropertyName("name")] public string Name { get; set; } = "";
    [JsonPropertyName("model")] public string Model { get; set; } = "";
    [JsonPropertyName("os")] public string Os { get; set; } = "";
    [JsonPropertyName("build")] public string Build { get; set; } = "";
    [JsonPropertyName("udid")] public string Udid { get; set; } = "";
    [JsonPropertyName("connection")] public string Connection { get; set; } = "";
}

public sealed class AppInfo
{
    [JsonPropertyName("bid")] public string Bid { get; set; } = "";
    [JsonPropertyName("name")] public string Name { get; set; } = "";
    [JsonPropertyName("version")] public string Version { get; set; } = "";
    [JsonPropertyName("game")] public bool Game { get; set; }
    [JsonPropertyName("path")] public string Path { get; set; } = "";

    [JsonIgnore]
    public string Initial
    {
        get
        {
            var trimmed = (Name ?? "").Trim();
            return trimmed.Length == 0 ? "?" : trimmed[..1].ToUpperInvariant();
        }
    }

    [JsonIgnore]
    public string KindLabel => Game ? "Potential Game" : "App";
}

public sealed class EnvItem
{
    [JsonPropertyName("key")] public string Key { get; set; } = "";
    [JsonPropertyName("label")] public string Label { get; set; } = "";
    [JsonPropertyName("detail")] public string Detail { get; set; } = "";
    [JsonPropertyName("ok")] public bool? Ok { get; set; }
    [JsonPropertyName("fix")] public string? Fix { get; set; }
}

public sealed record EnvironmentCheckResult(List<EnvItem> Items, string? Error);
