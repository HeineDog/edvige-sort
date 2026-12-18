# Installa Edvige Sort su questo PC (si lancia con un doppio clic su «Installa Edvige.bat»).
#  - controlla che ci sia Python (3.10 o più nuovo) e, se manca, si offre di installarlo
#  - prepara l'ambiente in .venv, dentro la cartella di Edvige, con le librerie che servono
#  - crea il collegamento «Edvige Sort» sul Desktop e nel menu Start
#  - se vuoi, fa partire Edvige da sola all'accensione del PC
# Si può rilanciare quando si vuole (per esempio dopo un aggiornamento): rifà solo quello che serve.
#
#   installa.ps1 -AvvioAutomatico si|no   risponde in anticipo alla domanda sull'avvio automatico
#   installa.ps1 -Rimuovi                 toglie collegamenti e avvio automatico (i tuoi dati restano)
param([ValidateSet("si", "no", "chiedi")][string]$AvvioAutomatico = "chiedi", [switch]$Rimuovi, [switch]$NonAprire)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$venv = Join-Path $root ".venv"
$pythonw = Join-Path $venv "Scripts\pythonw.exe"
$python = Join-Path $venv "Scripts\python.exe"
$desktopLink = Join-Path ([Environment]::GetFolderPath("Desktop")) "Edvige Sort.lnk"
$menuLink = Join-Path ([Environment]::GetFolderPath("Programs")) "Edvige Sort.lnk"
$startupLink = Join-Path ([Environment]::GetFolderPath("Startup")) "Edvige Sort.lnk"

function Write-Step($text) { Write-Host ""; Write-Host "» $text" -ForegroundColor Cyan }

function New-Link($path, $arguments, $description) {
    $shell = New-Object -ComObject WScript.Shell
    $link = $shell.CreateShortcut($path)
    $link.TargetPath = $pythonw
    $link.Arguments = "`"$(Join-Path $root 'avvia.pyw')`" $arguments".Trim()
    $link.WorkingDirectory = $root
    $link.Description = $description
    $icon = Join-Path $root "static\edvige.ico"
    if (Test-Path $icon) { $link.IconLocation = $icon }
    $link.Save()
}

if ($Rimuovi) {
    foreach ($l in @($desktopLink, $menuLink, $startupLink)) { if (Test-Path $l) { Remove-Item $l } }
    Write-Host "Collegamenti e avvio automatico tolti. La cartella di Edvige e i tuoi dati non sono stati toccati."
    return
}

Write-Host "Edvige Sort - installazione" -ForegroundColor Green
Write-Host "Cartella: $root"

# 1. Python
Write-Step "Cerco Python 3.10 o più nuovo"
function Find-Python {
    $candidates = @(@("py", "-3"), @("python"), @("python3"))
    foreach ($c in $candidates) {
        try {
            $exe = $c[0]; $rest = @($c | Select-Object -Skip 1)
            $out = & $exe @rest -c "import sys; print(sys.version_info >= (3, 10), sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0 -and "$out".StartsWith("True")) { return "$out".Substring(5).Trim() }
        } catch { }
    }
    return $null
}
$basePython = Find-Python
if (-not $basePython) {
    Write-Host "Python non è installato (o è troppo vecchio)." -ForegroundColor Yellow
    $ok = Read-Host "Lo installo ora con winget (Python 3.12, gratuito)? [S/n]"
    if ($ok -match "^(n|no)$") {
        Write-Host "Scaricalo da https://www.python.org/downloads/ (spunta «Add python.exe to PATH»), poi rilancia l'installazione."
        exit 1
    }
    winget install --id Python.Python.3.12 -e --scope user --accept-package-agreements --accept-source-agreements
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + [Environment]::GetEnvironmentVariable("Path", "Machine")
    $basePython = Find-Python
    if (-not $basePython) { Write-Host "Python installato: chiudi questa finestra e rilancia «Installa Edvige»." -ForegroundColor Yellow; exit 1 }
}
Write-Host "Trovato: $basePython"

# 2. Ambiente con le librerie
Write-Step "Preparo l'ambiente di Edvige (.venv) e scarico le librerie: la prima volta ci vuole qualche minuto"
if (-not (Test-Path $python)) { & $basePython -m venv $venv; if ($LASTEXITCODE) { throw "Non riesco a creare .venv" } }
& $python -m pip install --disable-pip-version-check --quiet --upgrade pip
& $python -m pip install --disable-pip-version-check --quiet -r (Join-Path $root "requirements.txt")
if ($LASTEXITCODE) { throw "Installazione delle librerie non riuscita: controlla la connessione e riprova." }
Write-Host "Fatto."

# 3. Collegamenti
Write-Step "Creo i collegamenti «Edvige Sort» sul Desktop e nel menu Start"
New-Link $desktopLink "" "Apri Edvige Sort"
New-Link $menuLink "" "Apri Edvige Sort"
Write-Host "Fatto."

# 4. Avvio automatico
if ($AvvioAutomatico -eq "chiedi") {
    $answer = Read-Host "Faccio partire Edvige da sola quando accendi il PC (in sottofondo, senza aprire finestre)? [S/n]"
    $AvvioAutomatico = if ($answer -match "^(n|no)$") { "no" } else { "si" }
}
if ($AvvioAutomatico -eq "si") {
    New-Link $startupLink "--nascosto" "Avvia Edvige Sort in sottofondo"
    Write-Host "Avvio automatico attivo."
} elseif (Test-Path $startupLink) {
    Remove-Item $startupLink
    Write-Host "Avvio automatico tolto."
}

# 5. Pulizia giornaliera già attiva? Va aggiornata con il nuovo ambiente
if (Get-ScheduledTask -TaskName "Edvige Sort - pulizia" -ErrorAction SilentlyContinue) {
    Write-Step "Aggiorno la pulizia giornaliera"
    & (Join-Path $root "attiva_pulizia.ps1")
}

Write-Host ""
Write-Host "Edvige Sort è installata." -ForegroundColor Green
Write-Host "Da ora la apri con il collegamento «Edvige Sort» sul Desktop."
if (-not $NonAprire) {
    Write-Host "La apro adesso: la prima volta ti guida a collegare Gmail."
    Start-Process -FilePath $pythonw -ArgumentList "`"$(Join-Path $root 'avvia.pyw')`"" -WorkingDirectory $root
}
