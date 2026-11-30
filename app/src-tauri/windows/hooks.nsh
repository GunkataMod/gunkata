; Hooks for the Windows installer and uninstaller (tauri.conf.json, bundle.windows.nsis.installerHooks).
;
; The app talks to the headset with the adb in its own folder ($INSTDIR\platform-tools\adb.exe). adb leaves a
; server process running, and Windows does not let a running program's file be replaced or deleted. The app
; stops a server it started when it closes (app/core/src/adbserver.rs); these hooks are for the times it could
; not: it crashed, it was ended from the Task Manager, or an older version that did not stop it is being updated.
;
; Only an adb.exe whose file is inside this installation's folder is stopped, found by its full path. An adb
; anywhere else (Android Studio's, SideQuest's, the person's own) is never touched: nothing here stops a
; process by name alone, and nothing asks "the" adb server to stop, since that would be whichever one is running.
;
; The folder is handed over in an environment variable, so that no character in its name can change the
; command. In the command, $$ is how NSIS writes a $.
; src-tauri/src/main.rs has the tests: one reads this file on every system, one runs the command on Windows.

!macro GUNKATA_STOP_OWN_ADB
  Push $0
  System::Call 'Kernel32::SetEnvironmentVariable(t, t)i ("GUNKATA_INSTDIR", "$INSTDIR")'
  nsExec::Exec `"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "if ($$env:GUNKATA_INSTDIR) { $$root = $$env:GUNKATA_INSTDIR.TrimEnd('\') + '\'; Get-CimInstance Win32_Process | Where-Object { $$_.Name -eq 'adb.exe' -and $$_.ExecutablePath -and $$_.ExecutablePath.StartsWith($$root, [System.StringComparison]::OrdinalIgnoreCase) } | ForEach-Object { Stop-Process -Id $$_.ProcessId -Force -ErrorAction SilentlyContinue; Wait-Process -Id $$_.ProcessId -Timeout 5 -ErrorAction SilentlyContinue } }"`
  Pop $0
  Pop $0
!macroend

!macro NSIS_HOOK_PREINSTALL
  !insertmacro GUNKATA_STOP_OWN_ADB
!macroend

!macro NSIS_HOOK_PREUNINSTALL
  !insertmacro GUNKATA_STOP_OWN_ADB
!macroend
