Option Explicit
Dim fso, shell, appDir, mainScript, pngIcon, icoIcon
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
appDir = fso.GetParentFolderName(WScript.ScriptFullName)
mainScript = fso.BuildPath(appDir, "src\main.py")
pngIcon = fso.BuildPath(appDir, "src\rstdraw.png")
icoIcon = fso.BuildPath(appDir, "src\rstdraw.ico")

' 1. Guard against running from inside an unextracted ZIP preview
If Not fso.FileExists(mainScript) Then
MsgBox "Please extract the downloaded ZIP file before running setup:" & vbCrLf & vbCrLf & _
"1. Right-click the downloaded .zip file." & vbCrLf & _
"2. Choose 'Extract All...' and click Extract." & vbCrLf & _
"3. Open the extracted folder and double-click Install_rstdraw.vbs.", _
vbExclamation, "rstdraw Setup - Extract ZIP First"
WScript.Quit 1
End If

' 2. Locate pythonw.exe (or pyw.exe)
Dim pywPath, pyExePath
pywPath = FindPythonW()
If pywPath = "" Then
Dim openDl
openDl = MsgBox("Python 3 with Tkinter was not found on this computer." & vbCrLf & vbCrLf & _
"rstdraw requires Python 3.10 or newer (from python.org)." & vbCrLf & _
"Would you like to open the Python download page now?", _
vbYesNo + vbCritical, "rstdraw Setup - Python Required")
If openDl = vbYes Then
shell.Run "python.org", 1, False
End If
WScript.Quit 1
End If

' 3. Generate Windows .ico from src\rstdraw.png using Python standard library
If fso.FileExists(pngIcon) Then
pyExePath = Replace(pywPath, "pythonw.exe", "python.exe")
If Not fso.FileExists(pyExePath) Then pyExePath = "python"
Dim icoCmd
icoCmd = """" & pyExePath & """ -c ""import pathlib, struct; p=pathlib.Path(r'" & pngIcon & "').read_bytes(); pathlib.Path(r'" & icoIcon & "').write_bytes(struct.pack('<HHHBBBBHHII',0,1,1,0,0,0,0,1,32,len(p),22)+p)"""
shell.Run icoCmd, 0, True
End If

' 4. Create Desktop and Start Menu shortcuts
Dim desktopDir, startMenuDir
desktopDir = shell.SpecialFolders("Desktop")
startMenuDir = shell.SpecialFolders("Programs")
CreateShortcut fso.BuildPath(desktopDir, "rstdraw.lnk"), pywPath, mainScript, appDir, icoIcon
CreateShortcut fso.BuildPath(startMenuDir, "rstdraw.lnk"), pywPath, mainScript, appDir, icoIcon

' 5. Confirm and offer immediate launch
Dim launchNow
launchNow = MsgBox("rstdraw has been set up!" & vbCrLf & vbCrLf & _
"Shortcuts have been added to your Desktop and Start Menu." & vbCrLf & _
"(Keep this folder in its current location so the shortcuts continue to work.)" & vbCrLf & vbCrLf & _
"Would you like to launch rstdraw now?", _
vbYesNo + vbInformation, "rstdraw Setup Complete")
If launchNow = vbYes Then
shell.CurrentDirectory = appDir
shell.Run """" & pywPath & """ """ & mainScript & """", 1, False
End If
Sub CreateShortcut(lnkPath, targetExe, scriptPath, workDir, iconFile)
Dim sc
Set sc = shell.CreateShortcut(lnkPath)
sc.TargetPath = targetExe
sc.Arguments = """" & scriptPath & """"
sc.WorkingDirectory = workDir
sc.Description = "rstdraw - Rhetorical Structure Theory Annotation Tool"
If fso.FileExists(iconFile) Then
sc.IconLocation = iconFile & ",0"
End If
sc.Save
End Sub
Function FindPythonW()
Dim candidates, c, execObj, outPath
' Try where pythonw first
On Error Resume Next
Set execObj = shell.Exec("cmd /c where pythonw.exe")
If Err.Number = 0 Then
Do While execObj.Status = 0
WScript.Sleep 50
Loop
outPath = Trim(execObj.StdOut.ReadLine())
If outPath <> "" And InStr(LCase(outPath), "windowsapps") = 0 And fso.FileExists(outPath) Then
FindPythonW = outPath
Exit Function
End If
End If
On Error GoTo 0
' Check standard python.org install locations
Dim localApp, progFiles, ver
localApp = shell.ExpandEnvironmentStrings("%LocalAppData%")
progFiles = shell.ExpandEnvironmentStrings("%ProgramFiles%")
For Each ver In Array("315", "314", "313", "312", "311", "310")
c = localApp & "\Programs\Python\Python" & ver & "\pythonw.exe"
If fso.FileExists(c) Then
FindPythonW = c
Exit Function
End If
c = progFiles & "\Python" & ver & "\pythonw.exe"
If fso.FileExists(c) Then
FindPythonW = c
Exit Function
End If
Next
' Fallback to pyw.exe launcher
Dim winDir
winDir = shell.ExpandEnvironmentStrings("%SystemRoot%")
If fso.FileExists(winDir & "\pyw.exe") Then
FindPythonW = winDir & "\pyw.exe"
Exit Function
End If
FindPythonW = ""
End Function
