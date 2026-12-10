# Office steps the Python libraries cannot do: Excel recalculates the workbook so its values are stored
# in the file, and PowerPoint embeds the fonts in the deck, saves the PDF and exports one PNG per slide.
param(
    [Parameter(Mandatory)] [ValidateSet("recalc", "deck")] [string] $Task,
    [Parameter(Mandatory)] [string] $Path,
    [string] $Pdf,
    [string] $PngDir
)
$ErrorActionPreference = "Stop"

function Close-Com($app) {
    $app.Quit()
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($app)
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}

if ($Task -eq "recalc") {
    $excel = New-Object -ComObject Excel.Application
    try {
        $excel.Visible = $false
        $excel.DisplayAlerts = $false
        $book = $excel.Workbooks.Open($Path)
        $excel.CalculateFull()
        $book.Save()
        $book.Close($false)
    }
    finally { Close-Com $excel }
    exit 0
}

$powerpoint = New-Object -ComObject PowerPoint.Application
try {
    # Open(FileName, ReadOnly, Untitled, WithWindow): no window, so nothing appears on screen.
    $deck = $powerpoint.Presentations.Open($Path, 0, 0, 0)
    # 24 = .pptx; the last argument embeds the TrueType fonts so the deck looks the same on any machine.
    # PowerPoint embeds them only when it saves under a new name, so the copy replaces the original below.
    $embedded = [IO.Path]::ChangeExtension($Path, ".embedded.pptx")
    $deck.SaveAs($embedded, 24, -1)
    if ($Pdf) { $deck.SaveAs($Pdf, 32) }
    if ($PngDir) {
        New-Item -ItemType Directory -Force $PngDir | Out-Null
        $i = 1
        foreach ($slide in $deck.Slides) {
            $slide.Export((Join-Path $PngDir ("slide-{0:d2}.png" -f $i)), "PNG", 1600, 900)
            $i++
        }
    }
    $deck.Close()
    Move-Item -Force $embedded $Path
}
finally { Close-Com $powerpoint }
