' 启动 WPF UI 版 Metal HUD 启动器（无控制台窗口）。
' 优先使用已构建的 exe；没有时用 启动.bat 构建并启动。
Dim fso, sh, here, exe, bat
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
here = fso.GetParentFolderName(WScript.ScriptFullName)
exe = here & "\wpf\MetalHudLauncher\bin\Release\net8.0-windows\MetalHudLauncher.exe"
bat = here & "\启动.bat"
If fso.FileExists(exe) Then
    sh.Run """" & exe & """", 0, False
ElseIf fso.FileExists(bat) Then
    sh.Run "cmd /c """ & bat & """", 0, False
Else
    MsgBox "未找到启动器或 启动.bat，请查看 README.md。", vbExclamation, "Metal HUD"
End If
