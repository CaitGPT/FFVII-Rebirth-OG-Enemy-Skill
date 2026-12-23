param(
    [ValidateSet('Install', 'Uninstall', 'Status')] [string]$Mode = 'Status',
    [Parameter(Mandatory = $true)] [string]$Game,
    [string]$NativeDll = (Join-Path (Split-Path $PSScriptRoot -Parent) 'build\native\Release\main.dll'),
    [string]$Rows = (Join-Path (Split-Path $PSScriptRoot -Parent) 'build\pak\Package\rows.bin'),
    [switch]$Dev,
    [string]$Backup = (Join-Path (Split-Path $PSScriptRoot -Parent) 'build\backups')
)
# Installs OG Enemy Skill (C++) into a game's UE4SS Mods folder. From Mastering Materia's installer.
#   -Mode Install   copies the DLL and rows.bin (-Rows: where Build-OGEnemySkillPak.ps1 put it), adds "OGEnemySkill : 1" above "Keybinds" in mods.txt (mods.txt backed up first)
#   -Mode Uninstall removes the folder and the line (mods.txt backed up first)
#   -Mode Status    shows what is installed and the hashes
#   -Dev            also writes dev.txt: enables the TEST-ONLY learn.txt. Never for a release.
# The game must be closed for Install/Uninstall. Settings that are there already are kept.
$ErrorActionPreference = 'Stop'
$mods = Join-Path $Game 'End\Binaries\Win64\ue4ss\Mods'
$modsTxt = Join-Path $mods 'mods.txt'
$cpp = Join-Path $mods 'OGEnemySkill'
$lineRe = '^\s*OGEnemySkill\s*:'

function Save-ModsTxt {
    New-Item -ItemType Directory -Force $Backup | Out-Null
    $stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
    Copy-Item -LiteralPath $modsTxt (Join-Path $Backup "mods.txt.$stamp")
}
function Write-Lines([string[]]$lines) {
    [System.IO.File]::WriteAllText($modsTxt, ($lines -join "`r`n") + "`r`n", (New-Object System.Text.UTF8Encoding($false)))
}

if ($Mode -ne 'Status' -and (Get-Process ff7rebirth_ -ErrorAction SilentlyContinue)) { throw 'Close the game first.' }

switch ($Mode) {
    'Install' {
        if (-not (Test-Path -LiteralPath $NativeDll)) { throw "Build the mod first: $NativeDll" }
        if (-not (Test-Path -LiteralPath $Rows)) { throw "Build the pak first, or give -Rows: $Rows" }
        Save-ModsTxt
        New-Item -ItemType Directory -Force (Join-Path $cpp 'dlls') | Out-Null
        Copy-Item -LiteralPath $NativeDll (Join-Path $cpp 'dlls\main.dll') -Force
        Copy-Item -LiteralPath $Rows (Join-Path $cpp 'rows.bin') -Force
        # The settings and their reLink page. An INI the player has changed stays.
        $page = Join-Path $Game 'End\Mods\OGEnemySkill'
        New-Item -ItemType Directory -Force $page | Out-Null
        $from = Join-Path (Split-Path $PSScriptRoot -Parent) 'package\End\Mods\OGEnemySkill'
        Copy-Item -LiteralPath (Join-Path $from 'reFramework.json') $page -Force
        if (-not (Test-Path -LiteralPath (Join-Path $page 'OGEnemySkill.ini'))) { Copy-Item -LiteralPath (Join-Path $from 'OGEnemySkill.ini') $page }
        $devFile = Join-Path $cpp 'dev.txt'
        if ($Dev) { [System.IO.File]::WriteAllText($devFile, "dev`r`n") } elseif (Test-Path $devFile) { Remove-Item $devFile }
        $lines = @(Get-Content -LiteralPath $modsTxt | Where-Object { $_ -notmatch $lineRe })
        $at = [Array]::FindIndex([string[]]$lines, [Predicate[string]]{ param($l) $l -match '^\s*Keybinds\s*:' })
        if ($at -lt 0) { $at = $lines.Count }
        $new = @()
        if ($at -gt 0) { $new += $lines[0..($at - 1)] }
        $new += 'OGEnemySkill : 1'
        if ($at -lt $lines.Count) { $new += $lines[$at..($lines.Count - 1)] }
        Write-Lines $new
        "installed to $cpp (dev: $([bool]$Dev))"
    }
    'Uninstall' {
        Save-ModsTxt
        if (Test-Path -LiteralPath $cpp) { Remove-Item -LiteralPath $cpp -Recurse -Force }
        $page = Join-Path $Game 'End\Mods\OGEnemySkill'
        if (Test-Path -LiteralPath $page) { Copy-Item -LiteralPath $page (Join-Path $Backup ('settings.' + (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ'))) -Recurse; Remove-Item -LiteralPath $page -Recurse -Force }
        Write-Lines @(Get-Content -LiteralPath $modsTxt | Where-Object { $_ -notmatch $lineRe })
        'uninstalled'
    }
    'Status' {
        Get-Content -LiteralPath $modsTxt | Where-Object { $_ -match $lineRe }
        $dll = Join-Path $cpp 'dlls\main.dll'
        if (Test-Path -LiteralPath $dll) { Get-FileHash -Algorithm SHA256 -LiteralPath $dll | Format-List Hash, Path } else { 'not installed' }
        if (Test-Path -LiteralPath (Join-Path $cpp 'dev.txt')) { 'dev.txt present: TEST-ONLY learn.txt enabled' }
        $log = Join-Path $cpp 'OGEnemySkill.log'
        if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log -Tail 20 }
    }
}
