#requires -Version 7.0
# SPDX-License-Identifier: Apache-2.0
# Dot-source from PowerShell 7. The default path never changes IDF sources.
[CmdletBinding()]
param(
    [string]$Idf = $env:IDF_PATH,
    [string]$Work = $env:ESP_VISION_WORK_DIR,
    [switch]$ApplyDisplayPatch
)

$LabplusBoard = 'LABPLUS_LEDONG_MAX_S31'
$LabplusRepo = (Resolve-Path -LiteralPath "$PSScriptRoot\..\.." -ErrorAction Stop).Path
if (!$Idf) { $Idf = Join-Path (Split-Path $LabplusRepo) 'esp-idf-v6.1.1' }
if (!$Work) { $Work = Join-Path ([IO.Path]::GetTempPath()) 'esp-vision' }
$LabplusIdf = (Resolve-Path -LiteralPath $Idf -ErrorAction Stop).Path
$LabplusWork = [IO.Path]::GetFullPath($Work, $PWD.Path)
$LabplusBuild = Join-Path $LabplusWork "build\$LabplusBoard\idf6.1.1"

$LabplusTools = & {
    $ErrorActionPreference = 'Stop'
    $PSNativeCommandUseErrorActionPreference = $false
    if (!$IsWindows -or ![Environment]::Is64BitProcess) { throw 'Use PowerShell 7 on Windows x64.' }
    foreach ($root in $LabplusRepo, $LabplusIdf) {
        $relative = [IO.Path]::GetRelativePath($root, $LabplusWork)
        if (![IO.Path]::IsPathRooted($relative) -and $relative -notmatch '^\.\.(\\|$)') {
            throw 'Choose a -Work directory outside the firmware and IDF checkouts.'
        }
    }
    $git = (Get-Command git.exe).Source
    $null = Get-Command python.exe
    if (!(Test-Path "$LabplusIdf\export.ps1") -or
        (git -C $LabplusIdf rev-parse HEAD) -ne '051e4c4eb20346e043cdd47bc388fde75ff8af63') {
        throw 'Set -Idf to a dedicated ESP-IDF v6.1.1 checkout.'
    }
    foreach ($entry in 'lib/micropython','lib/ulab','lib/zxing-cpp','lib/lv_binding_micropython','lib/lv_binding_micropython/pycparser') {
        $folder = Join-Path $LabplusRepo $entry
        $parent = if ($entry -like '*/pycparser') { Split-Path $folder } else { $LabplusRepo }
        $path = [IO.Path]::GetRelativePath($parent, $folder).Replace('\','/')
        $expected = git -C $parent rev-parse "HEAD:$path"
        if (!$expected -or !(Test-Path "$folder\.git") -or (git -C $folder rev-parse HEAD) -ne $expected) {
            throw "Check local changes in $entry before running git submodule update --init --recursive."
        }
    }

    $vswhere = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (!(Test-Path $vswhere)) { throw 'Install Visual Studio Build Tools with Desktop development with C++.' }
    $candidates = foreach ($vs in (& $vswhere -products '*' -all -property installationPath)) {
        if (![IO.Directory]::Exists($vs)) { continue }
        $bin = Join-Path $vs 'MSBuild\Current\Bin'
        if (!(Test-Path "$bin\MSBuild.exe")) { continue }
        foreach ($vc in (Get-ChildItem "$vs\VC\Tools\MSVC" -Directory -Filter '14.44.*' -ErrorAction SilentlyContinue)) {
            if (Test-Path "$($vc.FullName)\bin\Hostx64\x64\cl.exe") {
                [pscustomobject]@{ Version = $vc.Name; Bin = $bin }
            }
        }
    }
    $selected = $candidates | Sort-Object Version -Descending | Select-Object -First 1
    if (!$selected) { throw 'Install MSVC v143 x64/x86 14.44 and the Windows SDK in Visual Studio Installer.' }
    $gitBin = Join-Path (Split-Path (Split-Path $git)) 'usr\bin'
    if (Get-Command patch.exe -ErrorAction SilentlyContinue) { $gitBin = $null }
    elseif (!(Test-Path "$gitBin\patch.exe")) { throw 'Check Git for Windows for usr\bin\patch.exe.' }

    # Install in order so an existing VSYNC checkout only needs the DMA update.
    $patches = @(
        'esp-idf-v6.1-s31-parlio-rgb-vsync-driver.patch'
        'esp-idf-v6.1-s31-rgb-dma-stop.patch'
    )
    foreach ($name in $patches) {
        $patch = (Resolve-Path -LiteralPath "$PSScriptRoot\..\patches\$name").Path
        git -C $LabplusIdf apply --reverse --check $patch 2>$null
        if (!$LASTEXITCODE) { continue }
        if (!$ApplyDisplayPatch) { throw "Missing or mismatched $name. Review the IDF diff and see tools/windows/README.md for -ApplyDisplayPatch." }
        $changes = git -C $LabplusIdf status --porcelain
        if ($LASTEXITCODE) { throw 'Cannot check IDF changes.' }
        if ($name -eq $patches[1]) {
            $changes = $changes | Where-Object {
                $_ -notin ' M components/esp_lcd/rgb/esp_lcd_panel_rgb.c', ' M components/esp_lcd/rgb/include/esp_lcd_panel_rgb.h'
            }
        }
        if ($changes) { throw "Review unexpected IDF changes before applying $name." }
        git -C $LabplusIdf apply --check $patch
        if ($LASTEXITCODE) { throw "$name does not match this IDF checkout." }
        git -C $LabplusIdf apply $patch
        if ($LASTEXITCODE) { throw "Failed to apply $name." }
        git -C $LabplusIdf apply --reverse --check $patch
        if ($LASTEXITCODE) { throw "Verification failed for $name." }
    }
    [pscustomobject]@{ Version = $selected.Version; Bin = $selected.Bin; GitBin = $gitBin }
}

$env:ESP_VISION_WORK_DIR = $LabplusWork
$LabplusTemp = Join-Path $LabplusWork 'tmp'
$null = [IO.Directory]::CreateDirectory($LabplusTemp)
$env:TMPDIR = $env:TMP = $env:TEMP = $LabplusTemp
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$env:IDF_CCACHE_ENABLE = '1'
$env:VCToolsVersion = $LabplusTools.Version
$env:DefaultPlatformToolset = 'v143'
Set-Location -LiteralPath $LabplusRepo -ErrorAction Stop
. "$LabplusIdf\export.ps1"
if (!$env:IDF_PATH -or (Resolve-Path -LiteralPath $env:IDF_PATH).Path -ne $LabplusIdf) { throw 'IDF activation failed.' }
if ($LabplusTools.GitBin) { $env:Path += ";$($LabplusTools.GitBin)" }
$env:Path = "$($LabplusTools.Bin);$env:Path"
foreach ($LabplusCommand in 'idf.py','cmake.exe','ninja.exe','ccache.exe','riscv32-esp-elf-gcc.exe','MSBuild.exe','patch.exe') {
    $null = Get-Command $LabplusCommand -ErrorAction Stop
}
python -c "import sys, esptool; print('Python', sys.version.split()[0], sys.stdout.encoding); sys.exit(int(not sys.flags.utf8_mode))"
if ($LASTEXITCODE) { throw 'Check the IDF Python environment and UTF-8 settings.' }
idf.py --version
if ($LASTEXITCODE) { throw 'idf.py failed to start.' }
Write-Host "Ready | $LabplusBoard | $(git rev-parse --short HEAD) | MSVC $env:VCToolsVersion"
Write-Host "Build directory $LabplusBuild"
Write-Host 'idf.py --board $LabplusBoard -B $LabplusBuild build'
