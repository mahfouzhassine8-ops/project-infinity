Target amd64-unicode
Unicode true
ManifestDPIAware true
RequestExecutionLevel user
!include "MUI2.nsh"
!include "x64.nsh"
!include "LogicLib.nsh"
!define MUI_ICON "Infinity.ico"
!define MUI_UNICON "Infinity.ico"
!define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\ProjectInfinity.Windows.x64"
Name "Infinity Windows x64 QA 1"
OutFile "out/Infinity-Windows-x64-QA.exe"
InstallDir "$LOCALAPPDATA\Project Infinity\Windows"
VIProductVersion "1.0.0.1"
VIAddVersionKey "ProductName" "Infinity"
VIAddVersionKey "FileDescription" "Infinity Windows x64 QA 1 • Unsigned setup"
VIAddVersionKey "FileVersion" "1.0.0.1"
VIAddVersionKey "LegalCopyright" "Project Infinity and respective contributors"
SetCompressor zlib
SetDatablockOptimize off
CRCCheck force
ShowInstDetails show
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Install Infinity for Windows x64"
!define MUI_WELCOMEPAGE_TEXT "QA 1 is unsigned and awaits physical testing. Setup installs a private copy of the media engine and a separate Infinity profile for this user.$\r$\n$\r$\nClose Infinity and Kodi before continuing. Microsoft Visual C++ x64 may request administrator approval. No Android data is imported."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

!macro guard prefix
Function ${prefix}.onInit
  ${IfNot} ${IsNativeAMD64}
    MessageBox MB_ICONSTOP "Infinity requires an x64 Windows PC."
    Abort
  ${EndIf}
  SetRegView 64
  SetShellVarContext current
  System::Call 'kernel32::CreateMutexW(p 0, i 0, w "Local\ProjectInfinity.Windows.x64") p.r0 ?e'
  Pop $1
  ${If} $0 = 0
  ${OrIf} $1 = 183
    MessageBox MB_ICONSTOP "Close Infinity or the other setup window and try again."
    Abort
  ${EndIf}
  System::Call 'kernel32::OpenMutexW(i 0x100000, i 0, w "Kodi Media Center") p.r0'
  ${If} $0 != 0
    MessageBox MB_ICONSTOP "Close Kodi or Infinity before continuing."
    Abort
  ${EndIf}
FunctionEnd
!macroend
!insertmacro guard ""
!insertmacro guard "un"

Section "Infinity and the Windows x64 engine" SEC_MAIN
  SectionIn RO
  StrCpy $INSTDIR "$LOCALAPPDATA\Project Infinity\Windows"
  SetOutPath "$INSTDIR"
  ${If} ${FileExists} "$INSTDIR\InfinityEngine.bin"
  ${AndIfNot} ${FileExists} "$INSTDIR\Infinity.build"
    MessageBox MB_ICONSTOP "Unexpected existing files. Setup will not overwrite them."
    Abort
  ${EndIf}
  ReadRegDWORD $0 HKLM "SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" "Installed"
  ReadRegDWORD $1 HKLM "SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" "Minor"
  ${If} $0 != 1
  ${OrIf} $1 < 44
    InitPluginsDir
    File "/oname=$PLUGINSDIR\vc_redist.x64.exe" "out/vc_redist.x64.exe"
    ClearErrors
    ExecShellWait "open" "$PLUGINSDIR\vc_redist.x64.exe" "/install /passive /norestart" SW_SHOWNORMAL $2
    ${If} ${Errors}
      MessageBox MB_ICONSTOP "Install Microsoft Visual C++ x64 (14.44 or later), then run setup again."
      Abort
    ${EndIf}
    ${If} $2 = 3010
      SetRebootFlag true
    ${ElseIf} $2 != 0
    ${AndIf} $2 != 1638
      MessageBox MB_ICONSTOP "Visual C++ installation returned $2. Install the x64 runtime and try again."
      Abort
    ${EndIf}
  ${EndIf}
  SetOutPath "$INSTDIR"
  SetOverwrite on
  !include "out/files.nsh"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateDirectory "$LOCALAPPDATA\Project Infinity\Backups"
  CreateDirectory "$LOCALAPPDATA\Project Infinity\Recovery"
  CreateDirectory "$SMPROGRAMS\Infinity"
  CreateShortCut "$SMPROGRAMS\Infinity\Infinity.lnk" "$INSTDIR\Infinity.exe"
  CreateShortCut "$SMPROGRAMS\Infinity\Check for Windows updates.lnk" "$INSTDIR\Infinity.exe" "--updates"
  CreateShortCut "$SMPROGRAMS\Infinity\Installation and recovery.lnk" "$INSTDIR\INSTALL.txt"
  WriteRegStr HKCU "${UNKEY}" "DisplayName" "Infinity Windows x64 QA"
  WriteRegStr HKCU "${UNKEY}" "DisplayVersion" "1.0.0.1"
  WriteRegStr HKCU "${UNKEY}" "Publisher" "Project Infinity"
  WriteRegStr HKCU "${UNKEY}" "DisplayIcon" "$INSTDIR\Infinity.exe"
  WriteRegStr HKCU "${UNKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNKEY}" "UninstallString" '$\"$INSTDIR\Uninstall.exe$\"'
  WriteRegDWORD HKCU "${UNKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNKEY}" "NoRepair" 1
SectionEnd

Section /o "Desktop shortcut" SEC_SHORTCUT
  CreateShortcut "$DESKTOP\Infinity Windows QA.lnk" "$INSTDIR\Infinity.exe"
SectionEnd

Section "Uninstall"
  StrCpy $INSTDIR "$LOCALAPPDATA\Project Infinity\Windows"
  IfFileExists "$INSTDIR\Infinity.build" +2
    Abort
  ; Only remove the known distribution. No wildcard or recursive deletion.
  !include "out/remove.nsh"
  Delete "$INSTDIR\Uninstall.exe"
  Delete "$DESKTOP\Infinity Windows QA.lnk"
  Delete "$SMPROGRAMS\Infinity\Infinity.lnk"
  Delete "$SMPROGRAMS\Infinity\Check for Windows updates.lnk"
  Delete "$SMPROGRAMS\Infinity\Installation and recovery.lnk"
  RMDir "$SMPROGRAMS\Infinity"
  DeleteRegKey HKCU "${UNKEY}"
  RMDir "$INSTDIR"
SectionEnd
