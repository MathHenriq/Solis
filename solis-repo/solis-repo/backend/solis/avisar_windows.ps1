# Aviso do Windows (a notificação no canto da tela), pelo avisos.py.
#
# Pelo PowerShell, como o OCR (ocr_windows.ps1): o pacote de WinRT pro Python
# é bloqueado pelo Controle de Aplicativo do Windows, e o PowerShell é do
# sistema, assinado. O aviso sai com o nome e o ícone do Solis (28/12/2026): a
# identidade dele (AppUserModelID) é a do app (tauri.conf.json), registrada aqui
# no usuário, sem administrador, e vale também sem o instalador. Se o registro
# não deixar, sai em nome do PowerShell, com "Solis" na linha de baixo, como antes.
#
# Clicar no aviso abre a janela: pelo endereço solis:, que o app instalado
# registra (src-tauri/src/bandeja.rs). Sem ele, clicar só fecha o aviso.
#
# Entrada: JSON pela entrada padrão, {"titulo", "texto", "tag"}. O texto vai
# por nó de XML, nunca colado no XML: título com "<" ou "&" não quebra nada.
# Saída: "ok N", com N avisos desta tag na Central de Notificações (a prova de
# que o Windows recebeu).
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null

$aviso = [Console]::In.ReadToEnd() | ConvertFrom-Json
$app = 'com.solis.app'
$icone = Join-Path $PSScriptRoot 'icone.png'
$proprio = $true
try {
  $chave = "HKCU:\Software\Classes\AppUserModelId\$app"
  $tem = Get-ItemProperty $chave -ErrorAction SilentlyContinue
  if ($tem.DisplayName -ne 'Solis' -or $tem.IconUri -ne $icone) {
    New-Item $chave -Force | Out-Null
    New-ItemProperty $chave DisplayName -Value 'Solis' -Force | Out-Null
    New-ItemProperty $chave IconUri -Value $icone -Force | Out-Null
  }
} catch {
  $proprio = $false
  $app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
}

$clique = if (Test-Path 'HKCU:\Software\Classes\solis\shell\open\command') { ' activationType="protocol" launch="solis:abrir"' } else { '' }
$assinado = if ($proprio) { '' } else { '<text placement="attribution">Solis</text>' }
$xml = [Windows.Data.Xml.Dom.XmlDocument]::new()
$xml.LoadXml("<toast$clique><visual><binding template=`"ToastGeneric`"><text/><text/>$assinado</binding></visual></toast>")
$textos = $xml.GetElementsByTagName('text')
$textos.Item(0).AppendChild($xml.CreateTextNode($aviso.titulo)) | Out-Null
$textos.Item(1).AppendChild($xml.CreateTextNode($aviso.texto)) | Out-Null

$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
$toast.Tag = $aviso.tag
$toast.Group = 'solis'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show($toast)

$historico = [Windows.UI.Notifications.ToastNotificationManager]::History.GetHistory($app) | Where-Object { $_.Tag -eq $aviso.tag }
"ok $(@($historico).Count)"
