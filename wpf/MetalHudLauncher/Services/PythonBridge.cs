using System.Diagnostics;
using System.Text;
using System.Text.Json;

namespace MetalHudLauncher.Services;

public sealed record BridgeRunResult(bool Ok, JsonElement? Result, string Stderr, int ExitCode);

public static class PythonBridge
{
    public static async Task<BridgeRunResult> RunAsync(
        IEnumerable<string> args,
        Action<string>? onLog = null,
        CancellationToken ct = default)
    {
        var psi = new ProcessStartInfo
        {
            FileName = AppPaths.Python,
            WorkingDirectory = AppPaths.ProjectRoot,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8,
        };
        psi.ArgumentList.Add(AppPaths.BridgeScript);
        foreach (var arg in args)
        {
            psi.ArgumentList.Add(arg);
        }
        psi.Environment["PYTHONIOENCODING"] = "utf-8";
        psi.Environment["PYTHONUNBUFFERED"] = "1";

        using var process = new Process { StartInfo = psi };
        try
        {
            if (!process.Start())
            {
                return new BridgeRunResult(false, null, "Could not start the Python process.", -1);
            }
        }
        catch (Exception ex)
        {
            return new BridgeRunResult(false, null, $"Could not start Python ({AppPaths.Python} ): {ex.Message}", -1);
        }

        var stderrTask = process.StandardError.ReadToEndAsync(ct);
        JsonElement? result = null;
        var extraErrors = new StringBuilder();
        try
        {
            while (true)
            {
                var line = await process.StandardOutput.ReadLineAsync(ct);
                if (line is null)
                {
                    break;
                }
                if (string.IsNullOrWhiteSpace(line))
                {
                    continue;
                }
                try
                {
                    using var doc = JsonDocument.Parse(line);
                    var root = doc.RootElement.Clone();
                    var type = root.TryGetProperty("type", out var typeProp) ? typeProp.GetString() : null;
                    if (type == "log")
                    {
                        var text = root.TryGetProperty("text", out var textProp) ? textProp.GetString() : "";
                        onLog?.Invoke(text ?? "");
                    }
                    else if (type == "result")
                    {
                        result = root;
                    }
                }
                catch (Exception ex)
                {
                    extraErrors.AppendLine($"[bridge] Could not parse Python output: {ex.Message}");
                }
            }
            await process.WaitForExitAsync(ct);
        }
        catch (OperationCanceledException)
        {
            try { if (!process.HasExited) process.Kill(true); } catch { }
            throw;
        }

        var stderr = await stderrTask;
        if (extraErrors.Length > 0)
        {
            stderr = stderr + Environment.NewLine + extraErrors;
        }

        var ok = process.ExitCode == 0 && result is not null;
        if (ok && result is { } r && r.TryGetProperty("ok", out var okProp) && okProp.ValueKind == JsonValueKind.False)
        {
            ok = false;
        }
        return new BridgeRunResult(ok, result, stderr ?? "", process.ExitCode);
    }
}
