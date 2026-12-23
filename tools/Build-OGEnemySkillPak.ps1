[CmdletBinding(SupportsShouldProcess)]
param(
    # Build: apply data\og-enemy-skill.json to the game's tables and pack OGEnemySkill_P.
    # Install/Uninstall: copy the pak into, or out of, -Game's ~mods folder. Status: show what is installed there.
    [ValidateSet('Build', 'Install', 'Uninstall', 'Status')]
    [string]$Mode = 'Build',
    # The game folder to install into or inspect (not used by Build).
    [string]$Game = $null,
    # Machine paths, JSON (default tools\build-config.local.json; see build-config.example.json).
    [string]$ConfigPath = $null
)
# The new skills' data, in two parts, neither of which replaces a file of the game:
# - rows.bin: the new table rows. DataBuilder makes the seven tables with them (Staging, as in No Popups), checks them, and writes only the
#   new rows for the native part, which adds them to the game's tables in memory (native\src\additions.hpp). It goes beside the mod's dlls folder.
# - OGEnemySkill_P: the clips and the ability resources that tools\anim made, all new files, in one container (tools\anim\pack.py; retoc, with
#   Rebirth's 16-byte prefix: Junon Colosseum's recipe, which loads on Steam and Epic). The native part adds the clips to the party's motion sets.

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2

$ModRoot = Split-Path $PSScriptRoot -Parent
if (-not $ConfigPath) { $ConfigPath = Join-Path $PSScriptRoot 'build-config.local.json' }
$Config = [ordered]@{
    GameRoot    = $null  # a 1.005 game folder to read Rebirth's container prefix from
    VanillaRoot = $null  # the game's tables, exported: a folder containing End\Content\DataObject\Resident
    AnimWork    = $null  # what tools\anim made: build\ and vanilla\ (docs\ANIMATION-RESEARCH.md)
    Python      = 'python'
    BuildRoot   = (Join-Path $ModRoot 'build\pak')
}
if (Test-Path -LiteralPath $ConfigPath) {
    $local = Get-Content -LiteralPath $ConfigPath -Raw | ConvertFrom-Json
    foreach ($p in $local.PSObject.Properties) { if ($Config.Contains($p.Name)) { $Config[$p.Name] = $p.Value } }
}

$PackageName = 'OGEnemySkill_P'
$SpecFiles = @(Join-Path $ModRoot 'data\og-enemy-skill.json')
$Tables = @('LearningSkill', 'BattleAbility', 'BattleDamageSource', 'BattleAbilityResource', 'EnemyBookBattleAbility', 'EnemyBookBattleDamageSource', 'BattleStatusChange')
$Spec = Join-Path $Config.BuildRoot 'spec.json'
$BuilderBin = Join-Path $Config.BuildRoot 'DataBuilderBin'
$Builder = Join-Path $BuilderBin 'DataBuilder.dll'
$Package = Join-Path $Config.BuildRoot 'Package'
function Get-Triplet([string]$Directory) {
    '.pak', '.ucas', '.utoc' | ForEach-Object { Join-Path $Directory ($PackageName + $_) }
}
function Get-Sha([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash }
function Invoke-Build {
    foreach ($key in 'GameRoot', 'VanillaRoot', 'AnimWork') {
        if (-not $Config[$key]) { throw "Set $key in $ConfigPath (see build-config.example.json)." }
    }
    $staging = Join-Path $Config.BuildRoot 'Staging'
    $base = Join-Path $Config.BuildRoot 'Base'
    foreach ($dir in $staging, $Package, $base) {
        if (Test-Path -LiteralPath $dir) { Remove-Item -LiteralPath $dir -Recurse -Force }
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
    $baseTables = Join-Path $base 'End\Content\DataObject\Resident'
    New-Item -ItemType Directory -Path $baseTables -Force | Out-Null
    foreach ($table in $Tables) {
        Copy-Item -LiteralPath (Join-Path $Config.VanillaRoot "End\Content\DataObject\Resident\$table.uasset") -Destination $baseTables
    }

    $merged = @()
    foreach ($file in $SpecFiles) {
        $json = ((Get-Content -LiteralPath $file) | Where-Object { $_ -notmatch '^\s*//' }) -join "`n"
        $merged += @(($json | ConvertFrom-Json).tables)
    }
    $assets = @($merged | ForEach-Object { $_.asset })
    if (($assets | Select-Object -Unique).Count -ne $assets.Count) { throw 'A table is listed twice in the spec' }
    foreach ($asset in $assets) {
        if ($Tables -notcontains [IO.Path]::GetFileNameWithoutExtension($asset)) { throw "$asset is not in `$Tables" }
    }
    [ordered]@{ tables = $merged } | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $Spec -Encoding utf8

    # No shared MSBuild or compiler servers: they would outlive this build.
    & dotnet build (Join-Path $PSScriptRoot 'DataBuilder') -c Release -o $BuilderBin --nologo -v quiet `
        -nodeReuse:false -p:UseSharedCompilation=false
    if ($LASTEXITCODE -ne 0) { throw "DataBuilder build failed ($LASTEXITCODE)" }
    & dotnet $Builder build $Spec $base $staging
    if ($LASTEXITCODE -ne 0) { throw "DataBuilder failed ($LASTEXITCODE); nothing was packed" }
    foreach ($table in $Tables) {
        $relative = "End\Content\DataObject\Resident\$table.uasset"
        & dotnet $Builder compare (Join-Path $base $relative) (Join-Path $staging $relative) | Write-Host
    }

    & dotnet $Builder rows $Spec $staging (Join-Path $Package 'rows.bin') | Write-Host
    if ($LASTEXITCODE -ne 0) { throw "rows.bin failed ($LASTEXITCODE)" }

    & $Config.Python (Join-Path $PSScriptRoot 'anim\pack.py') (Join-Path $Config.BuildRoot 'Work') $Package $PackageName | Write-Host
    if ($LASTEXITCODE -ne 0) { throw "pack.py failed ($LASTEXITCODE)" }

    $manifest = [ordered]@{
        PackageName = $PackageName
        Base = @($Tables | ForEach-Object { [ordered]@{ Table = $_; SHA256 = (Get-Sha (Join-Path $baseTables "$_.uasset")) } })
        BuiltAt = (Get-Date).ToString('o')
        Specs = @($SpecFiles | ForEach-Object { [ordered]@{ Path = (Split-Path $_ -Leaf); SHA256 = (Get-Sha $_) } })
        Assets = @(Get-ChildItem -LiteralPath $staging -Recurse -File | ForEach-Object {
            [ordered]@{ Path = $_.FullName.Substring($staging.Length + 1); SHA256 = (Get-Sha $_.FullName) } })
        Animations = @(Get-ChildItem -LiteralPath (Join-Path $Config.AnimWork 'build\End') -Recurse -File | Where-Object { $_.BaseName -ne 'Battle00' } | ForEach-Object {
            [ordered]@{ Path = $_.FullName.Substring((Join-Path $Config.AnimWork 'build').Length + 1); SHA256 = (Get-Sha $_.FullName) } })
        Files = @((Get-Triplet $Package) + (Join-Path $Package 'rows.bin') | ForEach-Object {
            [ordered]@{ Name = Split-Path $_ -Leaf; Length = (Get-Item -LiteralPath $_).Length; SHA256 = (Get-Sha $_) } })
    }
    $manifest | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $Package 'manifest.json') -Encoding utf8
    Write-Host "Built $PackageName in $Package"
}

function Get-ModsDir {
    if (-not $Game) { throw 'Give -Game: the game folder (the one containing End).' }
    Join-Path $Game 'End\Content\Paks\~mods'
}
function Assert-GameClosed {
    if (Get-Process -Name 'ff7rebirth_' -ErrorAction SilentlyContinue) { throw 'Close the game first.' }
}

function Invoke-Install {
    Assert-GameClosed
    $modsDir = Get-ModsDir
    $manifest = Get-Content -LiteralPath (Join-Path $Package 'manifest.json') -Raw | ConvertFrom-Json
    New-Item -ItemType Directory -Path $modsDir -Force | Out-Null
    foreach ($file in @($manifest.Files | Where-Object Name -ne 'rows.bin')) {
        $source = Join-Path $Package $file.Name
        if ((Get-Sha $source) -ne $file.SHA256) { throw "Built $($file.Name) does not match its manifest" }
        if ($PSCmdlet.ShouldProcess($modsDir, "Copy $($file.Name)")) {
            Copy-Item -LiteralPath $source -Destination $modsDir -Force
            if ((Get-Sha (Join-Path $modsDir $file.Name)) -ne $file.SHA256) { throw "Installed $($file.Name) does not match the build" }
        }
    }
    Write-Host "Installed $PackageName into $modsDir"
}

function Invoke-Uninstall {
    Assert-GameClosed
    foreach ($path in Get-Triplet (Get-ModsDir)) {
        if ((Test-Path -LiteralPath $path) -and $PSCmdlet.ShouldProcess($path, 'Remove')) { Remove-Item -LiteralPath $path }
    }
    Write-Host "Removed $PackageName"
}

function Show-Status {
    foreach ($path in Get-Triplet (Get-ModsDir)) {
        if (Test-Path -LiteralPath $path) { "$(Split-Path $path -Leaf) $(Get-Sha $path)" } else { "missing: $path" }
    }
}

switch ($Mode) {
    'Build' { Invoke-Build }
    'Install' { Invoke-Install }
    'Uninstall' { Invoke-Uninstall }
    'Status' { Show-Status }
}
