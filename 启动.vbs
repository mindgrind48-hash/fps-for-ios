' Start the WPF Metal HUD launcher without a console window.
' Prefer the built EXE; otherwise use the batch launcher to build and start it.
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
    MsgBox "The launcher or batch file was not found. See README.md.", vbExclamation, "Metal HUD"
End If
