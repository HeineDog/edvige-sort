# Edvige Sort: attiva (o disattiva con -Disattiva) la pulizia giornaliera come attività pianificata di Windows.
# Ogni giorno alle 9:00 lancia cleanup.py; se il PC era spento, la lancia appena si accende.
param([switch]$Disattiva)

$name = "Edvige Sort - pulizia"
if ($Disattiva) {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
    "Pulizia giornaliera disattivata."
    return
}

$python = Join-Path $PSScriptRoot ".venv\Scripts\pythonw.exe"   # pythonw: nessuna finestra nera
if (-not (Test-Path $python)) { throw "Prima installa Edvige (doppio clic su «Installa Edvige.bat»)." }
$action = New-ScheduledTaskAction -Execute $python -Argument "cleanup.py" -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -Daily -At 9:00
$opts = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $opts `
    -Description "Sposta nel Cestino di Gmail le mail vecchie di Scartate/Newsletter (regole in Edvige)." -Force | Out-Null
"Pulizia giornaliera attiva: ogni giorno alle 9:00 (o appena accendi il PC)."
