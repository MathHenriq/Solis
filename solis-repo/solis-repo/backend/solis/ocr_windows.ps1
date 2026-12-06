# OCR do próprio Windows (Windows.Media.Ocr), pela reserva do ocr.py.
#
# Pelo PowerShell, e não por um pacote Python: o pacote de WinRT pro Python traz
# uma DLL sem assinatura, que o Controle de Aplicativo do Windows bloqueia
# (visto no notebook, 09/11/2026). O PowerShell é do sistema e já vem assinado.
#
# A imagem chega em base64 pela entrada padrão, e não num arquivo temporário:
# página de documento privado não passa pelo disco. O texto sai em UTF-8, uma
# linha por linha reconhecida.
# -Posicoes: cada linha sai como "x,y,largura,altura<TAB>texto", em pixels da
# imagem (a caixa que junta as palavras da linha): o texto da tela pra quem não
# vê imagem (corpo.py → tela_ler).
# -Continuo: fica ligado (a legenda da tela, legenda_tela.py, lê a janela a cada
# segundo, e abrir o PowerShell e o motor custava ~0,3 s e CPU toda vez): cada
# imagem chega numa linha de base64, e a resposta termina numa linha só com
# "<<fim>>". Linha vazia ou fim da entrada: sai.
param([string]$Lingua = 'pt-BR', [switch]$Posicoes, [switch]$Continuo)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Add-Type -AssemblyName System.Runtime.WindowsRuntime
$metodos = [System.WindowsRuntimeSystemExtensions].GetMethods()
$comResultado = ($metodos | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]
function Esperar($operacao, $tipo) {
    $tarefa = $comResultado.MakeGenericMethod($tipo).Invoke($null, @($operacao))
    $tarefa.Wait(-1) | Out-Null
    $tarefa.Result
}

[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime] | Out-Null
[Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime] | Out-Null
[Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime] | Out-Null
[Windows.Storage.Streams.DataWriter, Windows.Storage.Streams, ContentType = WindowsRuntime] | Out-Null

$motor = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new($Lingua))
if ($null -eq $motor) { $motor = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if ($null -eq $motor) { [Console]::Error.WriteLine('sem_lingua'); exit 3 }

function Ler([string]$base64) {
    $bytes = [Convert]::FromBase64String($base64)
    $fluxo = [Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
    $escritor = [Windows.Storage.Streams.DataWriter]::new($fluxo)
    $escritor.WriteBytes($bytes)
    Esperar ($escritor.StoreAsync()) ([uint32]) | Out-Null
    $escritor.DetachStream() | Out-Null
    $fluxo.Seek(0)

    $decodificador = Esperar ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($fluxo)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $imagem = Esperar ($decodificador.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $resultado = Esperar ($motor.RecognizeAsync($imagem)) ([Windows.Media.Ocr.OcrResult])
    foreach ($linha in $resultado.Lines) {
        if (-not $Posicoes) { $linha.Text; continue }
        $caixas = $linha.Words | ForEach-Object { $_.BoundingRect }
        $x0 = ($caixas | Measure-Object -Property X -Minimum).Minimum
        $y0 = ($caixas | Measure-Object -Property Y -Minimum).Minimum
        $x1 = ($caixas | ForEach-Object { $_.X + $_.Width } | Measure-Object -Maximum).Maximum
        $y1 = ($caixas | ForEach-Object { $_.Y + $_.Height } | Measure-Object -Maximum).Maximum
        '{0},{1},{2},{3}{4}{5}' -f [int]$x0, [int]$y0, [int]($x1 - $x0), [int]($y1 - $y0), "`t", $linha.Text
    }
}

if (-not $Continuo) {
    Ler ([Console]::In.ReadToEnd())
    exit 0
}
$saida = [Console]::Out
while ($true) {
    $entrada = [Console]::In.ReadLine()
    if ([string]::IsNullOrWhiteSpace($entrada)) { break }
    try {
        foreach ($l in (Ler $entrada)) { $saida.WriteLine($l) }
    } catch {
        $saida.WriteLine('<<erro>>' + $_.Exception.Message)
    }
    $saida.WriteLine('<<fim>>')
    $saida.Flush()
}
