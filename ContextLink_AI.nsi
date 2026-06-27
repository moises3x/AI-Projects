; ContextLink AI Installer Script
; NSIS Installer for Windows
; Run with: makensis ContextLink_AI.nsi

;--------------------------------
; Includes
!include "MUI2.nsh"
!include "x64.nsh"

;--------------------------------
; General

Name "ContextLink AI v0.1.0"
OutFile "dist\ContextLink_AI_Installer.exe"

; Default installation folder
InstallDir "$PROGRAMFILES\ContextLink AI"

; Request admin privileges
RequestExecutionLevel admin

;--------------------------------
; MUI Settings

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "LICENSE"
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_LANGUAGE "English"

;--------------------------------
; Installer Sections

Section "Install ContextLink AI"
  SetOutPath "$INSTDIR"

  ; Copy application files
  File /r "dist\ContextLink AI\*.*"

  ; Create shortcuts
  SetOutPath "$SMPROGRAMS\ContextLink AI"
  CreateDirectory "$SMPROGRAMS\ContextLink AI"

  CreateShortcut "$SMPROGRAMS\ContextLink AI\ContextLink AI.lnk" \
    "$INSTDIR\ContextLink AI.exe" \
    "" \
    "$INSTDIR\ContextLink AI.exe" \
    0

  CreateShortcut "$SMPROGRAMS\ContextLink AI\Uninstall.lnk" \
    "$INSTDIR\Uninstall.exe" \
    "" \
    "$INSTDIR\Uninstall.exe" \
    0

  ; Create desktop shortcut
  CreateShortcut "$DESKTOP\ContextLink AI.lnk" \
    "$INSTDIR\ContextLink AI.exe" \
    "" \
    "$INSTDIR\ContextLink AI.exe" \
    0

  ; Create uninstaller
  WriteUninstaller "$INSTDIR\Uninstall.exe"

  ; Write registry entries for Add/Remove Programs
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\ContextLink AI" \
    "DisplayName" "ContextLink AI"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\ContextLink AI" \
    "UninstallString" "$INSTDIR\Uninstall.exe"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\ContextLink AI" \
    "DisplayVersion" "0.1.0"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\ContextLink AI" \
    "Publisher" "ContextLink AI"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\ContextLink AI" \
    "URLInfoAbout" "https://github.com/moises3x/AI-Projects"

  SetOutPath "$INSTDIR"
  MessageBox MB_OK "ContextLink AI has been installed successfully!$\n$\nYou can now launch it from the Start Menu or Desktop."
SectionEnd

;--------------------------------
; Uninstaller Section

Section "Uninstall"
  ; Remove shortcuts
  RMDir /r "$SMPROGRAMS\ContextLink AI"
  Delete "$DESKTOP\ContextLink AI.lnk"

  ; Remove application files
  RMDir /r "$INSTDIR"

  ; Remove registry entries
  DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\ContextLink AI"

  MessageBox MB_OK "ContextLink AI has been uninstalled."
SectionEnd

;--------------------------------
; Installer Properties

VIProductVersion "0.1.0.0"
VIAddVersionKey "ProductName" "ContextLink AI"
VIAddVersionKey "ProductVersion" "0.1.0"
VIAddVersionKey "FileVersion" "0.1.0.0"
VIAddVersionKey "FileDescription" "Real-Time Meeting Intelligence Assistant"
VIAddVersionKey "LegalCopyright" "MIT License"
