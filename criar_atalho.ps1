# ============================================================
#  PW Classic Bot - Gera o icone e cria o atalho na Area de Trabalho
# ============================================================

$ErrorActionPreference = "Stop"
$dir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$icoPath = Join-Path $dir "pw_bot.ico"

# ── 1. Gera um icone simples (PW) caso ainda nao exista ──
if (-not (Test-Path $icoPath)) {
    try {
        Add-Type -AssemblyName System.Drawing
        $bmp = New-Object System.Drawing.Bitmap 64, 64
        $g = [System.Drawing.Graphics]::FromImage($bmp)
        $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAlias
        $g.Clear([System.Drawing.Color]::FromArgb(26, 122, 58))
        $font = New-Object System.Drawing.Font("Segoe UI", 24, [System.Drawing.FontStyle]::Bold)
        $brush = [System.Drawing.Brushes]::White
        $g.DrawString("PW", $font, $brush, 1, 14)
        $g.Dispose()

        $hicon = $bmp.GetHicon()
        $icon = [System.Drawing.Icon]::FromHandle($hicon)
        $fs = New-Object System.IO.FileStream($icoPath, [System.IO.FileMode]::Create)
        $icon.Save($fs)
        $fs.Close()
        $icon.Dispose()
        $bmp.Dispose()
        Write-Host "Icone criado: $icoPath"
    }
    catch {
        Write-Host "Nao foi possivel gerar o icone (sera usado um icone do Windows)."
    }
}

# ── 2. Cria o atalho na Area de Trabalho ──
$target = Join-Path $dir "iniciar_bot_silencioso.vbs"
$desktop = [Environment]::GetFolderPath("Desktop")
$lnkPath = Join-Path $desktop "PW Bot.lnk"

$ws = New-Object -ComObject WScript.Shell
$sc = $ws.CreateShortcut($lnkPath)
$sc.TargetPath = $target
$sc.WorkingDirectory = $dir
$sc.WindowStyle = 1
$sc.Description = "Perfect World Classic - Grind Bot"
if (Test-Path $icoPath) {
    $sc.IconLocation = "$icoPath,0"
}
else {
    $sc.IconLocation = "$env:SystemRoot\System32\shell32.dll,18"
}
$sc.Save()

Write-Host ""
Write-Host "Atalho criado na Area de Trabalho: 'PW Bot'"
Write-Host "Voce ja pode iniciar o bot clicando no icone."
