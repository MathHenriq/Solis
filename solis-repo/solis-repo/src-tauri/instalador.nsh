; O que o instalador do Solis faz alem do modelo do Tauri (tauri.instalador.conf.json).
;
; 1. O programa vai pra %LOCALAPPDATA%\Programs\Solis. O padrao do Tauri e
;    %LOCALAPPDATA%\Solis, a pasta dos modelos de voz (backend/solis/voz.py e
;    fala.py): o programa ficaria misturado com gigas de modelos.
; 2. A pasta servidor\ e trocada inteira a cada instalacao: um arquivo que a
;    versao nova nao tem mais nao sobra da antiga.

!macro SOLIS_PASTA
  StrCmp $INSTDIR "$LOCALAPPDATA\Solis" 0 +2
    StrCpy $INSTDIR "$LOCALAPPDATA\Programs\Solis"
!macroend

; Antes da tela que mostra a pasta (com janela).
!define MUI_CUSTOMFUNCTION_GUIINIT SolisPasta
Function SolisPasta
  !insertmacro SOLIS_PASTA
FunctionEnd

; Apaga a servidor\ esperando o servidor soltar os arquivos: ele desliga
; sozinho, em ate 8 s, depois que o app fecha (backend/solis/no_app.py).
!macro SOLIS_APAGAR_SERVIDOR ID
  StrCpy $R8 0
  solis_apagar_${ID}:
    IfFileExists "$INSTDIR\servidor\python\python314.dll" 0 solis_livre_${ID}
    ClearErrors
    Delete "$INSTDIR\servidor\python\python314.dll"
    IfErrors 0 solis_livre_${ID}
    IntOp $R8 $R8 + 1
    IntCmp $R8 30 solis_livre_${ID} 0 solis_livre_${ID}
    Sleep 500
    Goto solis_apagar_${ID}
  solis_livre_${ID}:
  RMDir /r "$INSTDIR\servidor"
!macroend

!macro NSIS_HOOK_PREINSTALL
  !insertmacro SOLIS_PASTA
  SetOutPath $INSTDIR
  !insertmacro CheckIfAppIsRunning "${MAINBINARYNAME}.exe" "${PRODUCTNAME}"
  !insertmacro SOLIS_APAGAR_SERVIDOR instalar
!macroend

!macro NSIS_HOOK_PREUNINSTALL
  !insertmacro CheckIfAppIsRunning "${MAINBINARYNAME}.exe" "${PRODUCTNAME}"
  !insertmacro SOLIS_APAGAR_SERVIDOR desinstalar
!macroend

; O endereco solis: (o app refaz ao abrir) e o nome dos avisos (avisar_windows.ps1).
!macro NSIS_HOOK_POSTUNINSTALL
  DeleteRegKey HKCU "Software\Classes\solis"
  DeleteRegKey HKCU "Software\Classes\AppUserModelId\com.solis.app"
!macroend
