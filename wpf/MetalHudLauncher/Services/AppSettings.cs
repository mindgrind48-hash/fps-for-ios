using System.IO;
using System.Text.Json;

namespace MetalHudLauncher.Services;

public sealed class AppSettings
{
    public string Theme { get; set; } = "system";

    private static IEnumerable<string> CandidatePaths()
    {
        var appData = Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData);
        var localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        if (!string.IsNullOrEmpty(appData))
            yield return System.IO.Path.Combine(appData, "MetalHudLauncher", "settings.json");
        if (!string.IsNullOrEmpty(localAppData))
            yield return System.IO.Path.Combine(localAppData, "MetalHudLauncher", "settings.json");
        yield return System.IO.Path.Combine(AppContext.BaseDirectory, "settings.json");
    }

    public static AppSettings Load()
    {
        foreach (var path in CandidatePaths())
        {
            try
            {
                if (File.Exists(path))
                {
                    return JsonSerializer.Deserialize<AppSettings>(File.ReadAllText(path)) ?? new AppSettings();
                }
            }
            catch
            {
                // Try the next candidate location.
            }
        }
        return new AppSettings();
    }

    public void Save()
    {
        foreach (var path in CandidatePaths())
        {
            try
            {
                var dir = System.IO.Path.GetDirectoryName(path);
                if (!string.IsNullOrEmpty(dir))
                {
                    Directory.CreateDirectory(dir);
                }
                File.WriteAllText(path, JsonSerializer.Serialize(this, new JsonSerializerOptions { WriteIndented = true }));
                return;
            }
            catch
            {
                // Some restricted environments block writes to AppData; fall back to the next location.
            }
        }
    }
}
