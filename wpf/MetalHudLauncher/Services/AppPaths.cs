using System.IO;

namespace MetalHudLauncher.Services;

public static class AppPaths
{
    public static string ProjectRoot { get; } = FindProjectRoot();
    public static string BridgeScript => Path.Combine(ProjectRoot, "hud_bridge.py");
    public static string Python { get; } = FindPython();

    private static string FindProjectRoot()
    {
        foreach (var start in new[] { AppContext.BaseDirectory, Environment.CurrentDirectory })
        {
            var dir = new DirectoryInfo(start);
            while (dir is not null)
            {
                if (File.Exists(Path.Combine(dir.FullName, "hud_bridge.py")))
                {
                    return dir.FullName;
                }
                dir = dir.Parent;
            }
        }
        throw new InvalidOperationException("Could not find hud_bridge.py. Run the app from the project folder or the repository's dist folder.");
    }

    private static string FindPython()
    {
        var configured = Environment.GetEnvironmentVariable("HUD_PYTHON");
        if (!string.IsNullOrWhiteSpace(configured) && File.Exists(configured))
        {
            return configured;
        }

        var path = Environment.GetEnvironmentVariable("PATH") ?? "";
        foreach (var part in path.Split(Path.PathSeparator, StringSplitOptions.RemoveEmptyEntries))
        {
            try
            {
                var candidate = Path.Combine(part.Trim(), "python.exe");
                if (File.Exists(candidate))
                {
                    return candidate;
                }
            }
            catch
            {
                // Ignore invalid PATH entries.
            }
        }

        var programFiles = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
        var localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        var candidates = new List<string>();
        foreach (var version in new[] { "313", "312", "311", "310" })
        {
            candidates.Add(Path.Combine(programFiles, $"Python{version}", "python.exe"));
            candidates.Add(Path.Combine(localAppData, "Programs", "Python", $"Python{version}", "python.exe"));
        }
        foreach (var candidate in candidates)
        {
            if (File.Exists(candidate))
            {
                return candidate;
            }
        }
        return "python";
    }
}
