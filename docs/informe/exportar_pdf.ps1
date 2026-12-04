# Abre el informe en Microsoft Word, actualiza los índices y los números de tabla y figura,
# guarda el .docx y lo exporta a PDF. Uso: powershell -ExecutionPolicy Bypass -File docs/informe/exportar_pdf.ps1
$ErrorActionPreference = 'Stop'
$carpeta = Split-Path -Parent $MyInvocation.MyCommand.Path
$docx = Join-Path $carpeta 'Informe_Parcial4_Arquitectura_Plugin_SUNAT.docx'
$pdf = Join-Path $carpeta 'Informe_Parcial4_Arquitectura_Plugin_SUNAT.pdf'

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $documento = $word.Documents.Open($docx)
    # Dos pasadas: la primera numera tablas y figuras, la segunda arma los índices con esos números.
    1..2 | ForEach-Object {
        $documento.Fields.Update() | Out-Null
        foreach ($indice in $documento.TablesOfContents) { $indice.Update() }
        foreach ($indice in $documento.TablesOfFigures) { $indice.Update() }
    }
    $documento.Save()
    $documento.ExportAsFixedFormat($pdf, 17)  # 17 = wdExportFormatPDF
    $documento.Close()
    Write-Output "PDF: $pdf"
}
finally {
    $word.Quit()
}
