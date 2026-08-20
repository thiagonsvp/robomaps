Set Fso = CreateObject("Scripting.FileSystemObject")
Set WshShell = CreateObject("WScript.Shell")
ProjectDir = Fso.GetParentFolderName(WScript.ScriptFullName)
WshShell.Run chr(34) & ProjectDir & "\run_crm.bat" & chr(34), 0
Set WshShell = Nothing
Set Fso = Nothing
