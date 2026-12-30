; Instalador por usuário (sem senha de administrador).
; Gerar o programa e depois o instalador, na pasta do EstrutCALC:
;   .venv\Scripts\python docs\gerar_manual.py
;   .venv\Scripts\python -m PyInstaller --noconfirm EstrutCALC.spec
; (se der "Acesso negado" em dist ou build, tire o atributo somente leitura das subpastas e gere de novo ANTES do instalador)
;   & "C:\Program Files (x86)\NSIS\makensis.exe" /INPUTCHARSET UTF8 instalador\estrutcalc.nsi
Unicode true
!include "MUI2.nsh"

!define NOME "EstrutCALC"
!define VERSAO "0.2.0" ; mesma do pyproject.toml
!define ORIGEM "..\dist\EstrutCALC"
!define CHAVE "Software\Microsoft\Windows\CurrentVersion\Uninstall\EstrutCALC"

Name "${NOME} ${VERSAO}"
OutFile "EstrutCALC-${VERSAO}-instalador.exe"
; pasta fixa, sem página de escolha: o desinstalador nunca apaga pastas do usuário
InstallDir "$LOCALAPPDATA\Programs\EstrutCALC"
RequestExecutionLevel user
SetCompressor /SOLID lzma

!define MUI_FINISHPAGE_RUN "$INSTDIR\EstrutCALC.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Abrir o EstrutCALC"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "..\LICENSE"
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "PortugueseBR"

Section "Programa"
  ; reinstalação: apaga só a pasta que pertence ao programa
  RMDir /r "$INSTDIR\_internal"
  SetOutPath "$INSTDIR"
  File /r "${ORIGEM}\*.*"
  File /oname=LICENSE.txt "..\LICENSE"
  File "..\docs\CONFERENCIA-NORMAS.md"
  File "..\docs\Manual_EstrutCALC.pdf"
  WriteUninstaller "$INSTDIR\desinstalar.exe"

  CreateShortCut "$SMPROGRAMS\${NOME}.lnk" "$INSTDIR\EstrutCALC.exe"
  CreateShortCut "$SMPROGRAMS\Manual do ${NOME}.lnk" "$INSTDIR\Manual_EstrutCALC.pdf"
  CreateShortCut "$DESKTOP\${NOME}.lnk" "$INSTDIR\EstrutCALC.exe"

  WriteRegStr HKCU "${CHAVE}" "DisplayName" "${NOME}"
  WriteRegStr HKCU "${CHAVE}" "DisplayVersion" "${VERSAO}"
  WriteRegStr HKCU "${CHAVE}" "DisplayIcon" "$INSTDIR\EstrutCALC.exe"
  WriteRegStr HKCU "${CHAVE}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${CHAVE}" "UninstallString" '"$INSTDIR\desinstalar.exe"'
  WriteRegStr HKCU "${CHAVE}" "QuietUninstallString" '"$INSTDIR\desinstalar.exe" /S'
  WriteRegDWORD HKCU "${CHAVE}" "NoModify" 1
  WriteRegDWORD HKCU "${CHAVE}" "NoRepair" 1
SectionEnd

Section "Uninstall"
  ; só arquivos do programa: projetos do usuário não são tocados
  RMDir /r "$INSTDIR\_internal"
  Delete "$INSTDIR\EstrutCALC.exe"
  Delete "$INSTDIR\LICENSE.txt"
  Delete "$INSTDIR\CONFERENCIA-NORMAS.md"
  Delete "$INSTDIR\Manual_EstrutCALC.pdf"
  Delete "$INSTDIR\desinstalar.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\${NOME}.lnk"
  Delete "$SMPROGRAMS\Manual do ${NOME}.lnk"
  Delete "$DESKTOP\${NOME}.lnk"
  DeleteRegKey HKCU "${CHAVE}"
SectionEnd
