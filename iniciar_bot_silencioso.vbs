' ============================================================
'  PW Classic Bot - Lancador silencioso (sem janela de console)
'  Este arquivo e o alvo do atalho "PW Bot" na Area de Trabalho.
' ============================================================
Option Explicit

Dim WshShell, fso, strDir, cmd

Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

' Pasta onde este script esta
strDir = fso.GetParentFolderName(WScript.ScriptFullName)
WshShell.CurrentDirectory = strDir

' Roda com pythonw (sem console). 0 = janela oculta, False = nao espera.
cmd = "pythonw """ & strDir & "\main.py"""

On Error Resume Next
WshShell.Run cmd, 0, False

' Se pythonw nao existir, tenta o launcher "pyw"
If Err.Number <> 0 Then
    Err.Clear
    WshShell.Run "pyw """ & strDir & "\main.py""", 0, False
End If
On Error Goto 0
