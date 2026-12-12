#Requires -Version 5.1
<#
.SYNOPSIS
    Fortnite Optimizer - weniger Input-Lag, stabilere FPS, bessere Latenz.

.DESCRIPTION
    Optimiert Windows und die Fortnite-Grafikeinstellungen (GameUserSettings.ini)
    fuer kompetitives Spielen. Alle Aenderungen werden vorher gesichert und
    koennen mit einem Klick rueckgaengig gemacht werden.

    Das Tool veraendert KEINE Spieldateien, injiziert nichts in den Prozess und
    beruehrt Easy Anti-Cheat nicht. Es schreibt nur Windows-Einstellungen und
    die Einstellungsdatei, die Fortnite selbst auch beim Speichern im Menue schreibt.

.PARAMETER Apply
    Ohne Oberflaeche: empfohlene Einstellungen direkt anwenden.

.PARAMETER Restore
    Ohne Oberflaeche: letztes Backup wiederherstellen.

.PARAMETER Preset
    Competitive (Performance-Modus, maximale FPS) oder Balanced (DirectX 12, niedrige Details).

.PARAMETER FpsLimit
    FPS-Limit. -1 = Bildwiederholrate des Monitors, 0 = unbegrenzt.
#>
[CmdletBinding()]
param(
    [switch]$Apply,
    [switch]$Restore,
    [ValidateSet('Competitive', 'Balanced')]
    [string]$Preset = 'Competitive',
    [int]$FpsLimit = -1
)

$ErrorActionPreference = 'Stop'
$AppVersion = '1.0.0'

# ---------------------------------------------------------------------------
# Admin-Rechte (noetig fuer Energieplan und GPU-Planung)
# ---------------------------------------------------------------------------
function Test-IsAdmin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    return ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

if (-not (Test-IsAdmin)) {
    $argList = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"")
    if ($Apply)   { $argList += '-Apply' }
    if ($Restore) { $argList += '-Restore' }
    $argList += @('-Preset', $Preset, '-FpsLimit', $FpsLimit)
    try {
        Start-Process -FilePath 'powershell.exe' -ArgumentList $argList -Verb RunAs | Out-Null
    } catch {
        Write-Host 'Administrator-Rechte wurden abgelehnt. Das Tool braucht sie, um Windows-Einstellungen zu aendern.' -ForegroundColor Red
        Start-Sleep -Seconds 4
    }
    exit
}

# ---------------------------------------------------------------------------
# Pfade
# ---------------------------------------------------------------------------
$DataRoot   = Join-Path $env:LOCALAPPDATA 'FortniteOptimizer'
$BackupRoot = Join-Path $DataRoot 'Backups'
$LogFile    = Join-Path $DataRoot 'log.txt'
$IniPath    = Join-Path $env:LOCALAPPDATA 'FortniteGame\Saved\Config\WindowsClient\GameUserSettings.ini'
New-Item -ItemType Directory -Path $BackupRoot -Force | Out-Null

$FortniteProcessNames = @('FortniteClient-Win64-Shipping', 'FortniteLauncher')

$script:LogBox = $null
$script:Backup = $null

function Write-Log {
    param([string]$Message, [ValidateSet('Info', 'Ok', 'Warn', 'Error')][string]$Level = 'Info')
    $prefix = @{ Info = '   '; Ok = '[OK] '; Warn = '[!] '; Error = '[FEHLER] ' }[$Level]
    $line = "$prefix$Message"
    Add-Content -Path $LogFile -Value ("{0}  {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $line) -ErrorAction SilentlyContinue
    if ($script:LogBox) {
        $script:LogBox.AppendText($line + [Environment]::NewLine)
        [System.Windows.Forms.Application]::DoEvents()
    } else {
        $color = @{ Info = 'Gray'; Ok = 'Green'; Warn = 'Yellow'; Error = 'Red' }[$Level]
        Write-Host $line -ForegroundColor $color
    }
}

# ---------------------------------------------------------------------------
# Systeminfos
# ---------------------------------------------------------------------------
function Get-MonitorRefreshRate {
    try {
        $rates = Get-CimInstance Win32_VideoController | Where-Object { $_.CurrentRefreshRate -gt 1 } |
            Select-Object -ExpandProperty CurrentRefreshRate
        if ($rates) { return [int](($rates | Measure-Object -Maximum).Maximum) }
    } catch { }
    return 60
}

function Get-GpuNames {
    try { return (Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name) -join ', ' }
    catch { return 'unbekannt' }
}

function Test-FortniteRunning {
    return [bool](Get-Process -Name $FortniteProcessNames -ErrorAction SilentlyContinue)
}

function Find-FortniteExe {
    $manifestDir = Join-Path $env:ProgramData 'Epic\EpicGamesLauncher\Data\Manifests'
    if (Test-Path $manifestDir) {
        foreach ($f in Get-ChildItem -Path $manifestDir -Filter '*.item' -ErrorAction SilentlyContinue) {
            try {
                $j = Get-Content -LiteralPath $f.FullName -Raw | ConvertFrom-Json
                if ($j.AppName -eq 'Fortnite' -or $j.DisplayName -eq 'Fortnite') {
                    $exe = Join-Path $j.InstallLocation 'FortniteGame\Binaries\Win64\FortniteClient-Win64-Shipping.exe'
                    if (Test-Path -LiteralPath $exe) { return $exe }
                }
            } catch { }
        }
    }
    $default = Join-Path $env:ProgramFiles 'Epic Games\Fortnite\FortniteGame\Binaries\Win64\FortniteClient-Win64-Shipping.exe'
    if (Test-Path -LiteralPath $default) { return $default }
    return $null
}

function Invoke-Native {
    # Fuehrt ein Konsolenprogramm aus, ohne dass Stderr-Ausgaben ein Abbruch ausloesen.
    param([string]$File, [string[]]$Arguments)
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $out = & $File @Arguments 2>&1 | Out-String
        return [pscustomobject]@{ Output = $out; ExitCode = $LASTEXITCODE }
    } finally {
        $ErrorActionPreference = $old
    }
}

function Get-ActivePowerScheme {
    $r = Invoke-Native 'powercfg' @('/getactivescheme')
    if ($r.Output -match '([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})') {
        return [pscustomobject]@{ Guid = $Matches[1]; Text = $r.Output.Trim() }
    }
    return $null
}

# ---------------------------------------------------------------------------
# Backup / Wiederherstellung
# ---------------------------------------------------------------------------
function Start-Backup {
    $dir = Join-Path $BackupRoot (Get-Date -Format 'yyyy-MM-dd_HH-mm-ss')
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
    $script:Backup = @{
        Dir         = $dir
        Created     = (Get-Date).ToString('s')
        Registry    = New-Object System.Collections.ArrayList
        PowerScheme = $null
        IniFile     = $null
    }
}

function Save-Backup {
    if (-not $script:Backup) { return }
    $obj = [pscustomobject]@{
        Version     = $AppVersion
        Created     = $script:Backup.Created
        Registry    = @($script:Backup.Registry)
        PowerScheme = $script:Backup.PowerScheme
        IniFile     = $script:Backup.IniFile
    }
    $obj | ConvertTo-Json -Depth 6 | Set-Content -Path (Join-Path $script:Backup.Dir 'backup.json') -Encoding UTF8
    Write-Log "Backup gespeichert: $($script:Backup.Dir)" 'Ok'
}

function Set-RegValue {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Name,
        [Parameter(Mandatory)]$Value,
        [ValidateSet('DWord', 'String')][string]$Type = 'DWord'
    )
    $existed = $false; $oldValue = $null; $oldType = $null
    if (Test-Path -LiteralPath $Path) {
        $key = Get-Item -LiteralPath $Path
        if ($key.GetValueNames() -contains $Name) {
            $existed  = $true
            $oldValue = $key.GetValue($Name, $null, 'DoNotExpandEnvironmentNames')
            $oldType  = $key.GetValueKind($Name).ToString()
        }
    } else {
        New-Item -Path $Path -Force | Out-Null
    }
    $already = $script:Backup.Registry | Where-Object { $_.Path -eq $Path -and $_.Name -eq $Name }
    if (-not $already) {
        [void]$script:Backup.Registry.Add([pscustomobject]@{
            Path = $Path; Name = $Name; Existed = $existed; Value = $oldValue; Type = $oldType
        })
    }
    New-ItemProperty -LiteralPath $Path -Name $Name -Value $Value -PropertyType $Type -Force | Out-Null
}

function Get-LatestBackupDir {
    $dirs = Get-ChildItem -Path $BackupRoot -Directory -ErrorAction SilentlyContinue |
        Where-Object { Test-Path (Join-Path $_.FullName 'backup.json') } |
        Sort-Object Name -Descending
    if ($dirs) { return $dirs[0].FullName }
    return $null
}

function Invoke-Restore {
    $dir = Get-LatestBackupDir
    if (-not $dir) { Write-Log 'Kein Backup gefunden - es gibt nichts wiederherzustellen.' 'Warn'; return }
    $data = Get-Content -LiteralPath (Join-Path $dir 'backup.json') -Raw | ConvertFrom-Json
    Write-Log "Stelle Backup vom $($data.Created) wieder her ..."

    foreach ($e in @($data.Registry)) {
        try {
            if ($e.Existed) {
                if (-not (Test-Path -LiteralPath $e.Path)) { New-Item -Path $e.Path -Force | Out-Null }
                $val = $e.Value
                if ($e.Type -eq 'Binary')      { $val = [byte[]]@($e.Value) }
                if ($e.Type -eq 'MultiString') { $val = [string[]]@($e.Value) }
                New-ItemProperty -LiteralPath $e.Path -Name $e.Name -Value $val -PropertyType $e.Type -Force | Out-Null
            } else {
                Remove-ItemProperty -LiteralPath $e.Path -Name $e.Name -ErrorAction SilentlyContinue
            }
        } catch {
            Write-Log "Registry $($e.Path)\$($e.Name): $($_.Exception.Message)" 'Error'
        }
    }
    Write-Log 'Windows-Einstellungen zurueckgesetzt.' 'Ok'

    if ($data.PowerScheme) {
        $r = Invoke-Native 'powercfg' @('/setactive', $data.PowerScheme)
        if ($r.ExitCode -eq 0) { Write-Log 'Vorheriger Energieplan aktiviert.' 'Ok' }
        else { Write-Log 'Vorheriger Energieplan konnte nicht aktiviert werden.' 'Warn' }
    }

    if ($data.IniFile) {
        $src = Join-Path $dir $data.IniFile
        if (Test-Path -LiteralPath $src) {
            if (Test-FortniteRunning) {
                Write-Log 'Fortnite laeuft - die Fortnite-Einstellungen werden nicht zurueckgesetzt. Spiel schliessen und erneut versuchen.' 'Warn'
            } else {
                Copy-Item -LiteralPath $src -Destination $IniPath -Force
                Write-Log 'Fortnite-Einstellungen (GameUserSettings.ini) wiederhergestellt.' 'Ok'
            }
        }
    }

    Set-MouseAccelerationLive -Enabled ((Get-ItemProperty 'HKCU:\Control Panel\Mouse').MouseSpeed -ne '0')
    Rename-Item -LiteralPath $dir -NewName ((Split-Path $dir -Leaf) + '_wiederhergestellt') -ErrorAction SilentlyContinue
    Write-Log 'Wiederherstellung abgeschlossen. Ein Neustart wird empfohlen.' 'Ok'
}

# ---------------------------------------------------------------------------
# Windows-Optimierungen
# ---------------------------------------------------------------------------
if (-not ('FnOpt.Native' -as [type])) {
    Add-Type -Namespace FnOpt -Name Native -MemberDefinition @'
[DllImport("user32.dll", SetLastError = true)]
public static extern bool SystemParametersInfo(uint uiAction, uint uiParam, int[] pvParam, uint fWinIni);
'@
}

function Set-MouseAccelerationLive {
    param([bool]$Enabled)
    # SPI_SETMOUSE = 0x0004, SPIF_UPDATEINIFILE | SPIF_SENDCHANGE = 3
    $vals = if ($Enabled) { [int[]](6, 10, 1) } else { [int[]](0, 0, 0) }
    [void][FnOpt.Native]::SystemParametersInfo(0x0004, 0, $vals, 3)
}

function Set-UltimatePowerPlan {
    $active = Get-ActivePowerScheme
    if ($active -and -not $script:Backup.PowerScheme) { $script:Backup.PowerScheme = $active.Guid }

    $ultimateBase = 'e9a42b02-d5df-448d-aa00-03f14749eb61'
    $highPerf     = '8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c'
    $guidFile     = Join-Path $DataRoot 'ultimate-scheme.txt'
    $list         = (Invoke-Native 'powercfg' @('/list')).Output
    $target       = $null

    if (Test-Path $guidFile) {
        $g = (Get-Content $guidFile -Raw).Trim()
        if ($g -and $list -match [regex]::Escape($g)) { $target = $g }
    }
    if (-not $target -and $list -match $ultimateBase) { $target = $ultimateBase }
    if (-not $target) {
        $r = Invoke-Native 'powercfg' @('-duplicatescheme', $ultimateBase)
        if ($r.ExitCode -eq 0 -and $r.Output -match '([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})') {
            $target = $Matches[1]
            Set-Content -Path $guidFile -Value $target
        }
    }
    if ($target) {
        if ((Invoke-Native 'powercfg' @('/setactive', $target)).ExitCode -eq 0) {
            Write-Log 'Energieplan "Ultimative Leistung" aktiviert (CPU taktet nicht mehr herunter).' 'Ok'
            return
        }
    }
    if ((Invoke-Native 'powercfg' @('/setactive', $highPerf)).ExitCode -eq 0) {
        Write-Log 'Energieplan "Hoechstleistung" aktiviert.' 'Ok'
        return
    }
    Write-Log 'Energieplaene sind auf diesem Geraet gesperrt (typisch bei Laptops mit Modern Standby). Stelle unter Einstellungen > System > Netzbetrieb den Energiemodus auf "Beste Leistung" und lass das Netzteil eingesteckt.' 'Warn'
}

function Set-GameMode {
    Set-RegValue 'HKCU:\Software\Microsoft\GameBar' 'AutoGameModeEnabled' 1
    Set-RegValue 'HKCU:\Software\Microsoft\GameBar' 'AllowAutoGameMode' 1
    Write-Log 'Windows-Spielmodus aktiviert (priorisiert das Spiel, keine Update-Neustarts beim Zocken).' 'Ok'
}

function Disable-GameDvr {
    Set-RegValue 'HKCU:\System\GameConfigStore' 'GameDVR_Enabled' 0
    Set-RegValue 'HKCU:\Software\Microsoft\Windows\CurrentVersion\GameDVR' 'AppCaptureEnabled' 0
    Write-Log 'Xbox-Hintergrundaufnahme (Game DVR) deaktiviert - spart GPU-Leistung und Frametime-Spikes.' 'Ok'
}

function Set-GpuPreferences {
    param([bool]$GpuHighPerf, [bool]$WindowedOptimizations)
    $key = 'HKCU:\Software\Microsoft\DirectX\UserGpuPreferences'
    if ($GpuHighPerf) {
        $exe = Find-FortniteExe
        if ($exe) {
            Set-RegValue $key $exe 'GpuPreference=2;' 'String'
            Write-Log 'Fortnite nutzt jetzt immer die leistungsstarke Grafikkarte (wichtig bei Laptops mit 2 GPUs).' 'Ok'
        } else {
            Write-Log 'Fortnite-Installation nicht gefunden - GPU-Zuweisung uebersprungen.' 'Warn'
        }
    }
    if ($WindowedOptimizations) {
        $current = ''
        if (Test-Path -LiteralPath $key) {
            $current = (Get-Item -LiteralPath $key).GetValue('DirectXUserGlobalSettings', '')
        }
        $parts = [ordered]@{}
        foreach ($p in ($current -split ';')) {
            if ($p -match '^\s*([^=]+)=(.*)$') { $parts[$Matches[1].Trim()] = $Matches[2].Trim() }
        }
        $parts['SwapEffectUpgradeEnable'] = '1'
        $newValue = (($parts.Keys | ForEach-Object { "$_=$($parts[$_])" }) -join ';') + ';'
        Set-RegValue $key 'DirectXUserGlobalSettings' $newValue 'String'
        Write-Log '"Optimierungen fuer Spiele im Fenstermodus" aktiviert (niedrigere Latenz im Fenstermodus).' 'Ok'
    }
}

function Disable-MouseAcceleration {
    Set-RegValue 'HKCU:\Control Panel\Mouse' 'MouseSpeed' '0' 'String'
    Set-RegValue 'HKCU:\Control Panel\Mouse' 'MouseThreshold1' '0' 'String'
    Set-RegValue 'HKCU:\Control Panel\Mouse' 'MouseThreshold2' '0' 'String'
    Set-MouseAccelerationLive -Enabled $false
    Write-Log 'Mausbeschleunigung ("Zeigerpraezision verbessern") deaktiviert - 1:1 Aim.' 'Ok'
}

function Enable-Hags {
    Set-RegValue 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers' 'HwSchMode' 2
    Write-Log 'Hardwarebeschleunigte GPU-Planung aktiviert (wirkt nach Neustart).' 'Ok'
}

# ---------------------------------------------------------------------------
# Fortnite GameUserSettings.ini
# ---------------------------------------------------------------------------
function Get-FileEncoding {
    param([string]$Path)
    $bytes = [System.IO.File]::ReadAllBytes($Path)
    if ($bytes.Length -ge 2 -and $bytes[0] -eq 0xFF -and $bytes[1] -eq 0xFE) { return [System.Text.Encoding]::Unicode }
    if ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF) { return New-Object System.Text.UTF8Encoding($true) }
    return New-Object System.Text.UTF8Encoding($false)
}

function Find-IniSection {
    param([System.Collections.Generic.List[string]]$Lines, [string]$Section)
    $header = "[$Section]"
    for ($i = 0; $i -lt $Lines.Count; $i++) {
        if ($Lines[$i].Trim() -ieq $header) {
            $end = $Lines.Count
            for ($j = $i + 1; $j -lt $Lines.Count; $j++) {
                if ($Lines[$j].TrimStart().StartsWith('[')) { $end = $j; break }
            }
            return [pscustomobject]@{ Start = $i; End = $end }
        }
    }
    return $null
}

function Set-IniValue {
    param([System.Collections.Generic.List[string]]$Lines, [string]$Section, [string]$Key, [string]$Value)
    $sec = Find-IniSection $Lines $Section
    if (-not $sec) {
        if ($Lines.Count -gt 0 -and $Lines[$Lines.Count - 1].Trim() -ne '') { $Lines.Add('') }
        $Lines.Add("[$Section]")
        $Lines.Add("$Key=$Value")
        return
    }
    $pattern = '^\s*' + [regex]::Escape($Key) + '\s*='
    for ($i = $sec.Start + 1; $i -lt $sec.End; $i++) {
        if ($Lines[$i] -match $pattern) { $Lines[$i] = "$Key=$Value"; return }
    }
    $insertAt = $sec.End
    while ($insertAt -gt $sec.Start + 1 -and $Lines[$insertAt - 1].Trim() -eq '') { $insertAt-- }
    $Lines.Insert($insertAt, "$Key=$Value")
}

function Remove-IniValue {
    param([System.Collections.Generic.List[string]]$Lines, [string]$Section, [string]$Key)
    $sec = Find-IniSection $Lines $Section
    if (-not $sec) { return }
    $pattern = '^\s*' + [regex]::Escape($Key) + '\s*='
    for ($i = $sec.End - 1; $i -gt $sec.Start; $i--) {
        if ($Lines[$i] -match $pattern) { $Lines.RemoveAt($i) }
    }
}

function Get-FortniteSettings {
    param([string]$PresetName, [int]$Fps)

    $main = '/Script/FortniteGame.FortGameUserSettings'
    $s = New-Object System.Collections.ArrayList
    function Add-S($sec, $k, $v) { [void]$s.Add([pscustomobject]@{ Section = $sec; Key = $k; Value = $v }) }

    # Fuer beide Presets
    Add-S $main 'FrameRateLimit'              ('{0}.000000' -f $Fps)
    Add-S $main 'bUseVSync'                   'False'
    Add-S $main 'bMotionBlur'                 'False'
    Add-S $main 'bShowGrass'                  'False'
    Add-S $main 'bRayTracing'                 'False'
    Add-S $main 'bDisableMouseAcceleration'   'True'
    Add-S $main 'bShowFPS'                    'True'
    Add-S $main 'FullscreenMode'              '0'
    Add-S $main 'LastConfirmedFullscreenMode' '0'
    Add-S $main 'PreferredFullscreenMode'     '0'

    $sg = 'ScalabilityGroups'
    Add-S $sg 'sg.ResolutionQuality'         '100.000000'
    Add-S $sg 'sg.AntiAliasingQuality'       '0'
    Add-S $sg 'sg.ShadowQuality'             '0'
    Add-S $sg 'sg.GlobalIlluminationQuality' '0'
    Add-S $sg 'sg.ReflectionQuality'         '0'
    Add-S $sg 'sg.PostProcessQuality'        '0'
    Add-S $sg 'sg.EffectsQuality'            '0'
    Add-S $sg 'sg.FoliageQuality'            '0'
    Add-S $sg 'sg.ShadingQuality'            '0'

    if ($PresetName -eq 'Competitive') {
        # Performance-Modus: deutlich mehr FPS und niedrigere Latenz, besonders auf CPU/GPU der Mittelklasse
        Add-S $sg 'sg.ViewDistanceQuality' '2'
        Add-S $sg 'sg.TextureQuality'      '0'
        Add-S 'D3DRHIPreference' 'PreferredRHI'          'dx11'
        Add-S 'D3DRHIPreference' 'PreferredFeatureLevel' 'es31'
    } else {
        # DirectX 12 mit niedrigen Details: Reflex + DLSS verfuegbar, sauberere Optik
        Add-S $sg 'sg.ViewDistanceQuality' '2'
        Add-S $sg 'sg.TextureQuality'      '1'
        Add-S 'D3DRHIPreference' 'PreferredRHI' 'dx12'
    }
    return $s
}

function Set-FortniteConfig {
    param([string]$PresetName, [int]$Fps)

    if (Test-FortniteRunning) {
        Write-Log 'Fortnite laeuft gerade. Spiel komplett schliessen, sonst ueberschreibt es die Einstellungen beim Beenden.' 'Error'
        return
    }
    if (-not (Test-Path -LiteralPath $IniPath)) {
        Write-Log 'GameUserSettings.ini nicht gefunden. Starte Fortnite einmal bis in die Lobby, schliesse es und fuehre das Tool erneut aus.' 'Warn'
        return
    }

    Copy-Item -LiteralPath $IniPath -Destination (Join-Path $script:Backup.Dir 'GameUserSettings.ini') -Force
    $script:Backup.IniFile = 'GameUserSettings.ini'

    $item = Get-Item -LiteralPath $IniPath
    if ($item.IsReadOnly) { $item.IsReadOnly = $false; Write-Log 'Schreibschutz der INI entfernt (sonst speichert Fortnite keine Aenderungen).' 'Info' }

    $encoding = Get-FileEncoding $IniPath
    $lines = New-Object 'System.Collections.Generic.List[string]'
    foreach ($l in [System.IO.File]::ReadAllLines($IniPath, $encoding)) { $lines.Add($l) }

    foreach ($s in (Get-FortniteSettings -PresetName $PresetName -Fps $Fps)) {
        Set-IniValue $lines $s.Section $s.Key $s.Value
    }
    if ($PresetName -ne 'Competitive') {
        Remove-IniValue $lines 'D3DRHIPreference' 'PreferredFeatureLevel'
    }

    [System.IO.File]::WriteAllLines($IniPath, $lines, $encoding)

    $fpsText = if ($Fps -eq 0) { 'unbegrenzt' } else { "$Fps" }
    $modeText = if ($PresetName -eq 'Competitive') { 'Performance-Modus' } else { 'DirectX 12, niedrige Details' }
    Write-Log "Fortnite: $modeText, Vollbild, V-Sync aus, Motion Blur aus, FPS-Limit $fpsText." 'Ok'
    Write-Log 'Im Spiel noch pruefen: Video > NVIDIA Reflex "Ein + Boost" (falls NVIDIA-Karte; im Performance-Modus nicht verfuegbar).' 'Info'
}

# ---------------------------------------------------------------------------
# Netzwerk-Test
# ---------------------------------------------------------------------------
function Test-NetworkQuality {
    param([string]$Target = '1.1.1.1', [int]$Count = 30)

    Write-Log "Netzwerk-Test: $Count Pings an $Target ..."
    $ping = New-Object System.Net.NetworkInformation.Ping
    $times = New-Object System.Collections.Generic.List[double]
    $lost = 0
    for ($i = 0; $i -lt $Count; $i++) {
        try {
            $r = $ping.Send($Target, 1000)
            if ($r.Status -eq 'Success') { $times.Add([double]$r.RoundtripTime) } else { $lost++ }
        } catch { $lost++ }
        if ($script:LogBox) { [System.Windows.Forms.Application]::DoEvents() }
        Start-Sleep -Milliseconds 100
    }
    $ping.Dispose()

    if ($times.Count -eq 0) { Write-Log 'Keine Antwort erhalten - Internetverbindung pruefen.' 'Error'; return }

    $avg = ($times | Measure-Object -Average).Average
    $min = ($times | Measure-Object -Minimum).Minimum
    $max = ($times | Measure-Object -Maximum).Maximum
    $jitter = 0
    if ($times.Count -gt 1) {
        $diffs = for ($i = 1; $i -lt $times.Count; $i++) { [math]::Abs($times[$i] - $times[$i - 1]) }
        $jitter = ($diffs | Measure-Object -Average).Average
    }
    $lossPct = [math]::Round(100 * $lost / $Count, 1)
    Write-Log ("Ping {0:N0} ms (min {1:N0} / max {2:N0}), Jitter {3:N1} ms, Paketverlust {4} %" -f $avg, $min, $max, $jitter, $lossPct)

    if ($lossPct -gt 0) { Write-Log 'Paketverlust erkannt - das fuehlt sich im Spiel wie Lag/Teleportieren an.' 'Warn' }
    if ($jitter -gt 5)  { Write-Log 'Hoher Jitter - schwankende Verbindung. LAN-Kabel statt WLAN hilft meist am meisten.' 'Warn' }
    if ($lossPct -eq 0 -and $jitter -le 5) { Write-Log 'Verbindung ist stabil.' 'Ok' }

    try {
        $wifi = Get-NetAdapter -ErrorAction Stop | Where-Object {
            $_.Status -eq 'Up' -and ($_.PhysicalMediaType -match '802\.11|Wireless' -or $_.InterfaceDescription -match 'Wi-?Fi|Wireless|WLAN')
        }
        if ($wifi) { Write-Log "Du bist per WLAN verbunden ($($wifi[0].Name)). Fuer niedrigste Latenz: LAN-Kabel verwenden." 'Warn' }
    } catch { }
    Write-Log 'Tipp: In Fortnite unter Spiel > Region die Region mit dem niedrigsten Ping waehlen.'
}

# ---------------------------------------------------------------------------
# Gesamtablauf
# ---------------------------------------------------------------------------
function Invoke-Optimize {
    param([hashtable]$Options)

    Write-Log "=== Optimierung gestartet ($(Get-Date -Format 'HH:mm:ss')) ==="
    Start-Backup
    $steps = @(
        @{ On = $Options.PowerPlan;  Name = 'Energieplan';     Do = { Set-UltimatePowerPlan } },
        @{ On = $Options.GameMode;   Name = 'Spielmodus';      Do = { Set-GameMode } },
        @{ On = $Options.GameDvr;    Name = 'Game DVR';        Do = { Disable-GameDvr } },
        @{ On = ($Options.GpuPref -or $Options.WindowedOpt); Name = 'GPU-Einstellungen'; Do = { Set-GpuPreferences -GpuHighPerf $Options.GpuPref -WindowedOptimizations $Options.WindowedOpt } },
        @{ On = $Options.Mouse;      Name = 'Maus';            Do = { Disable-MouseAcceleration } },
        @{ On = $Options.Hags;       Name = 'GPU-Planung';     Do = { Enable-Hags } },
        @{ On = $Options.Fortnite;   Name = 'Fortnite-Config'; Do = { Set-FortniteConfig -PresetName $Options.Preset -Fps $Options.Fps } }
    )
    try {
        foreach ($st in $steps) {
            if (-not $st.On) { continue }
            try { & $st.Do }
            catch { Write-Log "$($st.Name): $($_.Exception.Message)" 'Error' }
        }
    } finally {
        Save-Backup
    }
    Write-Log '=== Fertig! Starte den PC neu, damit alles wirkt. ===' 'Ok'
}

function Get-DefaultOptions {
    param([int]$Fps)
    return @{
        PowerPlan = $true; GameMode = $true; GameDvr = $true; GpuPref = $true; WindowedOpt = $true
        Mouse = $true; Hags = $false; Fortnite = $true; Preset = $Preset; Fps = $Fps
    }
}

# ---------------------------------------------------------------------------
# Kommandozeilen-Modus
# ---------------------------------------------------------------------------
if ($Apply -or $Restore) {
    if ($Restore) { Invoke-Restore }
    else {
        $fps = if ($FpsLimit -lt 0) { Get-MonitorRefreshRate } else { $FpsLimit }
        Invoke-Optimize (Get-DefaultOptions -Fps $fps)
    }
    Write-Host ''
    Read-Host 'Enter zum Beenden'
    exit
}

# ---------------------------------------------------------------------------
# Oberflaeche
# ---------------------------------------------------------------------------
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

$bg      = [System.Drawing.Color]::FromArgb(24, 26, 33)
$panel   = [System.Drawing.Color]::FromArgb(34, 37, 46)
$fg      = [System.Drawing.Color]::FromArgb(230, 232, 238)
$muted   = [System.Drawing.Color]::FromArgb(150, 156, 170)
$accent  = [System.Drawing.Color]::FromArgb(56, 132, 255)
$font    = New-Object System.Drawing.Font('Segoe UI', 9.5)
$fontB   = New-Object System.Drawing.Font('Segoe UI Semibold', 10)
$fontH   = New-Object System.Drawing.Font('Segoe UI Semibold', 16)

$form = New-Object System.Windows.Forms.Form
$form.Text = "Fortnite Optimizer $AppVersion"
$form.Size = New-Object System.Drawing.Size(900, 720)
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedSingle'
$form.MaximizeBox = $false
$form.BackColor = $bg
$form.ForeColor = $fg
$form.Font = $font

$tip = New-Object System.Windows.Forms.ToolTip
$tip.AutoPopDelay = 20000

$title = New-Object System.Windows.Forms.Label
$title.Text = 'Fortnite Optimizer'
$title.Font = $fontH
$title.ForeColor = $fg
$title.Location = New-Object System.Drawing.Point(20, 14)
$title.AutoSize = $true
$form.Controls.Add($title)

$sub = New-Object System.Windows.Forms.Label
$sub.Text = 'Weniger Input-Lag, stabile FPS, bessere Latenz - alles mit Backup und rueckgaengig machbar.'
$sub.ForeColor = $muted
$sub.Location = New-Object System.Drawing.Point(22, 48)
$sub.AutoSize = $true
$form.Controls.Add($sub)

# Systeminfo
$refresh  = Get-MonitorRefreshRate
$gpus     = Get-GpuNames
$fnExe    = Find-FortniteExe
$ps       = Get-ActivePowerScheme
$psName   = if ($ps -and $ps.Text -match '\((.+)\)\s*$') { $Matches[1] } else { 'unbekannt' }

$info = New-Object System.Windows.Forms.Label
$info.Location = New-Object System.Drawing.Point(22, 74)
$info.Size = New-Object System.Drawing.Size(840, 40)
$info.ForeColor = $muted
$info.Text = ("Grafikkarte: {0}   |   Monitor: {1} Hz   |   Energieplan: {2}`nFortnite: {3}" -f $gpus, $refresh, $psName,
    $(if ($fnExe) { 'gefunden' } else { 'Installation nicht gefunden (Fortnite-Einstellungen gehen trotzdem, falls schon einmal gestartet)' }))
$form.Controls.Add($info)

function New-Group([string]$text, [int]$x, [int]$y, [int]$w, [int]$h) {
    $g = New-Object System.Windows.Forms.GroupBox
    $g.Text = $text
    $g.Font = $fontB
    $g.ForeColor = $fg
    $g.BackColor = $panel
    $g.Location = New-Object System.Drawing.Point($x, $y)
    $g.Size = New-Object System.Drawing.Size($w, $h)
    $form.Controls.Add($g)
    return $g
}

function New-Check($parent, [string]$text, [int]$y, [bool]$checked, [string]$tooltip) {
    $c = New-Object System.Windows.Forms.CheckBox
    $c.Text = $text
    $c.Font = $font
    $c.ForeColor = $fg
    $c.Checked = $checked
    $c.Location = New-Object System.Drawing.Point(14, $y)
    $c.Size = New-Object System.Drawing.Size(400, 24)
    $parent.Controls.Add($c)
    $tip.SetToolTip($c, $tooltip)
    return $c
}

$gWin = New-Group 'Windows' 20 120 420 270
$cbPower  = New-Check $gWin 'Energieplan "Ultimative Leistung"' 28 $true 'CPU bleibt auf vollem Takt - weniger Frametime-Spikes. Mehr Stromverbrauch.'
$cbGame   = New-Check $gWin 'Windows-Spielmodus an' 56 $true 'Windows priorisiert das Spiel und verschiebt Updates/Hintergrundaufgaben.'
$cbDvr    = New-Check $gWin 'Xbox-Hintergrundaufnahme (Game DVR) aus' 84 $true 'Die staendige Hintergrundaufnahme kostet GPU-Leistung. Clips per Game Bar gehen danach nicht mehr automatisch.'
$cbGpu    = New-Check $gWin 'Fortnite immer auf Hochleistungs-GPU' 112 $true 'Wichtig bei Laptops: verhindert, dass Fortnite auf der schwachen Onboard-Grafik laeuft.'
$cbWinOpt = New-Check $gWin 'Optimierungen fuer Fenstermodus-Spiele' 140 $true 'Windows 11 Funktion: niedrigere Latenz fuer Spiele im (randlosen) Fenstermodus.'
$cbMouse  = New-Check $gWin 'Mausbeschleunigung aus (1:1 Aim)' 168 $true 'Deaktiviert "Zeigerpraezision verbessern" - Mausbewegung ist immer gleich, egal wie schnell.'
$cbHags   = New-Check $gWin 'Hardwarebeschleunigte GPU-Planung (Neustart)' 196 $false 'Kann die Latenz leicht senken und wird fuer DLSS Frame Generation benoetigt. Bei manchen aelteren Karten/Treibern instabil - darum standardmaessig aus.'

$gFn = New-Group 'Fortnite' 455 120 410 270
$cbFn = New-Check $gFn 'Fortnite-Grafikeinstellungen optimieren' 28 $true 'Aendert GameUserSettings.ini. Fortnite muss dafuer geschlossen sein.'

$lblPreset = New-Object System.Windows.Forms.Label
$lblPreset.Text = 'Profil:'
$lblPreset.Font = $font
$lblPreset.Location = New-Object System.Drawing.Point(16, 66)
$lblPreset.AutoSize = $true
$gFn.Controls.Add($lblPreset)

$cmbPreset = New-Object System.Windows.Forms.ComboBox
$cmbPreset.DropDownStyle = 'DropDownList'
$cmbPreset.Font = $font
$cmbPreset.Location = New-Object System.Drawing.Point(110, 62)
$cmbPreset.Size = New-Object System.Drawing.Size(280, 26)
[void]$cmbPreset.Items.Add('Competitive - Performance-Modus (max. FPS)')
[void]$cmbPreset.Items.Add('Balanced - DirectX 12 + Reflex (niedrig)')
$cmbPreset.SelectedIndex = if ($Preset -eq 'Balanced') { 1 } else { 0 }
$gFn.Controls.Add($cmbPreset)
$tip.SetToolTip($cmbPreset, "Competitive: Performance-Modus, die meisten FPS und niedrigste Latenz auf den meisten PCs.`nBalanced: DirectX 12 - fuer starke NVIDIA-Karten, damit Reflex 'Ein + Boost' nutzbar ist.")

$lblFps = New-Object System.Windows.Forms.Label
$lblFps.Text = 'FPS-Limit:'
$lblFps.Font = $font
$lblFps.Location = New-Object System.Drawing.Point(16, 104)
$lblFps.AutoSize = $true
$gFn.Controls.Add($lblFps)

$fpsValues = New-Object System.Collections.ArrayList
$cmbFps = New-Object System.Windows.Forms.ComboBox
$cmbFps.DropDownStyle = 'DropDownList'
$cmbFps.Font = $font
$cmbFps.Location = New-Object System.Drawing.Point(110, 100)
$cmbFps.Size = New-Object System.Drawing.Size(280, 26)
[void]$cmbFps.Items.Add("Monitor ($refresh Hz) - empfohlen"); [void]$fpsValues.Add($refresh)
foreach ($v in 60, 120, 144, 165, 240, 360) { if ($v -ne $refresh) { [void]$cmbFps.Items.Add("$v FPS"); [void]$fpsValues.Add($v) } }
[void]$cmbFps.Items.Add('Unbegrenzt'); [void]$fpsValues.Add(0)
$cmbFps.SelectedIndex = 0
if ($FpsLimit -ge 0) { $idx = $fpsValues.IndexOf($FpsLimit); if ($idx -ge 0) { $cmbFps.SelectedIndex = $idx } }
$gFn.Controls.Add($cmbFps)
$tip.SetToolTip($cmbFps, "Ein Limit, das dein PC stabil halten kann, gibt gleichmaessigere Frametimes und weniger Input-Lag als schwankende, unbegrenzte FPS.`nSchafft dein PC die Monitor-Hz nicht stabil, waehle einen niedrigeren Wert.")

$fnNote = New-Object System.Windows.Forms.Label
$fnNote.Font = $font
$fnNote.ForeColor = $muted
$fnNote.Location = New-Object System.Drawing.Point(16, 140)
$fnNote.Size = New-Object System.Drawing.Size(380, 120)
$fnNote.Text = "Setzt: Vollbild, V-Sync aus, Motion Blur aus, Gras aus, Schatten/Effekte/Nachbearbeitung niedrig, 3D-Aufloesung 100 %, Sichtweite weit, FPS-Anzeige an.`n`nFortnite vorher komplett schliessen!"
$gFn.Controls.Add($fnNote)

# Buttons
function New-Button([string]$text, [int]$x, [int]$w, [System.Drawing.Color]$color) {
    $b = New-Object System.Windows.Forms.Button
    $b.Text = $text
    $b.Font = $fontB
    $b.FlatStyle = 'Flat'
    $b.FlatAppearance.BorderSize = 0
    $b.BackColor = $color
    $b.ForeColor = [System.Drawing.Color]::White
    $b.Location = New-Object System.Drawing.Point($x, 402)
    $b.Size = New-Object System.Drawing.Size($w, 40)
    $b.Cursor = [System.Windows.Forms.Cursors]::Hand
    $form.Controls.Add($b)
    return $b
}

$btnApply   = New-Button 'Optimieren' 20 260 $accent
$btnNet     = New-Button 'Netzwerk testen' 292 180 ([System.Drawing.Color]::FromArgb(60, 64, 78))
$btnRestore = New-Button 'Rueckgaengig machen' 484 200 ([System.Drawing.Color]::FromArgb(60, 64, 78))
$btnFolder  = New-Button 'Backups' 696 169 ([System.Drawing.Color]::FromArgb(60, 64, 78))

$logBox = New-Object System.Windows.Forms.TextBox
$logBox.Multiline = $true
$logBox.ReadOnly = $true
$logBox.ScrollBars = 'Vertical'
$logBox.BackColor = [System.Drawing.Color]::FromArgb(16, 17, 22)
$logBox.ForeColor = $fg
$logBox.BorderStyle = 'None'
$logBox.Font = New-Object System.Drawing.Font('Consolas', 9.5)
$logBox.Location = New-Object System.Drawing.Point(20, 456)
$logBox.Size = New-Object System.Drawing.Size(845, 210)
$form.Controls.Add($logBox)
$script:LogBox = $logBox

$allButtons = @($btnApply, $btnNet, $btnRestore, $btnFolder)
function Set-Busy([bool]$busy) {
    foreach ($b in $allButtons) { $b.Enabled = -not $busy }
    $form.Cursor = if ($busy) { [System.Windows.Forms.Cursors]::WaitCursor } else { [System.Windows.Forms.Cursors]::Default }
}

$btnApply.Add_Click({
    if ($cbFn.Checked -and (Test-FortniteRunning)) {
        [void][System.Windows.Forms.MessageBox]::Show('Fortnite laeuft noch. Bitte das Spiel (und den Fortnite-Prozess) komplett schliessen und dann erneut auf "Optimieren" klicken.', 'Fortnite Optimizer', 'OK', 'Warning')
        return
    }
    Set-Busy $true
    try {
        $opts = @{
            PowerPlan   = $cbPower.Checked
            GameMode    = $cbGame.Checked
            GameDvr     = $cbDvr.Checked
            GpuPref     = $cbGpu.Checked
            WindowedOpt = $cbWinOpt.Checked
            Mouse       = $cbMouse.Checked
            Hags        = $cbHags.Checked
            Fortnite    = $cbFn.Checked
            Preset      = $(if ($cmbPreset.SelectedIndex -eq 1) { 'Balanced' } else { 'Competitive' })
            Fps         = [int]$fpsValues[$cmbFps.SelectedIndex]
        }
        Invoke-Optimize $opts
        $r = [System.Windows.Forms.MessageBox]::Show("Fertig! Damit alle Aenderungen wirken, sollte der PC neu gestartet werden.`n`nJetzt neu starten?", 'Fortnite Optimizer', 'YesNo', 'Question')
        if ($r -eq 'Yes') { Restart-Computer -Force }
    } catch {
        Write-Log $_.Exception.Message 'Error'
    } finally {
        Set-Busy $false
    }
})

$btnNet.Add_Click({
    Set-Busy $true
    try { Test-NetworkQuality } catch { Write-Log $_.Exception.Message 'Error' } finally { Set-Busy $false }
})

$btnRestore.Add_Click({
    $r = [System.Windows.Forms.MessageBox]::Show('Alle Aenderungen der letzten Optimierung rueckgaengig machen?', 'Fortnite Optimizer', 'YesNo', 'Question')
    if ($r -ne 'Yes') { return }
    Set-Busy $true
    try { Invoke-Restore } catch { Write-Log $_.Exception.Message 'Error' } finally { Set-Busy $false }
})

$btnFolder.Add_Click({ Start-Process explorer.exe $BackupRoot })

Write-Log 'Bereit. Haken setzen und auf "Optimieren" klicken. Fahre mit der Maus ueber eine Option fuer Details.'
if (-not (Test-Path -LiteralPath $IniPath)) {
    Write-Log 'Fortnite-Einstellungsdatei fehlt noch: Fortnite einmal starten und wieder schliessen.' 'Warn'
}

[void]$form.ShowDialog()
