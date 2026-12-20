# SPDX-License-Identifier: Apache-2.0
# Windows PowerShell 5.1+; runs as the current user. Keep this file ASCII.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('workbuddy','codex')][string]$Client,
    [string]$BaseUrl,
    [ValidateSet('install','version','check-update','update','rollback','uninstall')][string]$Action = 'install'
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Set-StrictMode -Version Latest
$Client = $Client.ToLowerInvariant()
$Action = $Action.ToLowerInvariant()
$root = if ($env:LABPLUS_HOME) { [IO.Path]::GetFullPath($env:LABPLUS_HOME) } else { Join-Path $HOME '.labplus' }
$state = Join-Path $root "$Client\active.json"
$active = $null
if (Test-Path -LiteralPath $state) {
    $record = Get-Content -LiteralPath $state -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($record.PSObject.Properties['current']) { $active = $record.current }
}
if ($Action -ne 'install' -and !$active) { throw "No managed installation for $Client" }
if (!$BaseUrl -and $active) { $BaseUrl = $active.base }
if (!$BaseUrl -or $BaseUrl -cnotmatch '^https://[a-z0-9.-]+(:[0-9]{1,5})?/?$|^http://127\.0\.0\.1:[0-9]{1,5}/?$') {
    throw 'Use the HTTPS origin of the trusted Labplus site, without a path.'
}
$BaseUrl = $BaseUrl.TrimEnd('/')
if (([uri]$BaseUrl).GetLeftPart([UriPartial]::Authority) -cne $BaseUrl) { throw 'Use a canonical origin' }
if ($active -and $active.base -cne $BaseUrl) { throw 'Server changed. Check the address or uninstall first.' }
if ($Client -eq 'workbuddy') {
    $profileRoot = if ($env:LABPLUS_WORKBUDDY_HOME) { $env:LABPLUS_WORKBUDDY_HOME } else { Join-Path $HOME '.workbuddy' }
    if (!(Test-Path -LiteralPath $profileRoot -PathType Container)) { throw 'Open WorkBuddy once, then exit it from the system tray.' }
    if (!$env:LABPLUS_WORKBUDDY_HOME -and (Get-Process -Name WorkBuddy,WorkBuddy-app -ErrorAction SilentlyContinue)) {
        throw 'Please exit WorkBuddy from the system tray before managing the plugin.'
    }
} elseif (!(Get-Command codex.exe -ErrorAction SilentlyContinue)) {
    throw 'Codex CLI (codex.exe) is required. Enable the Codex CLI in your terminal and retry.'
}

function Get-LabplusDigest([string]$File) {
    $sha = [Security.Cryptography.SHA256]::Create()
    $stream = [IO.File]::OpenRead($File)
    try { return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '') }
    finally { $stream.Dispose(); $sha.Dispose() }
}

function Receive-LabplusFile([string]$Url, [string]$File, [long]$Limit, [string]$Hash) {
    $request = [Net.HttpWebRequest]::Create($Url)
    $request.AllowAutoRedirect = $false
    $request.Timeout = 30000
    $request.ReadWriteTimeout = 30000
    $response = $request.GetResponse()
    try {
        if ([int]$response.StatusCode -ne 200 -or $response.ContentLength -gt $Limit) { throw "Unexpected response from $Url" }
        $inputStream = $response.GetResponseStream()
        $outputStream = [IO.File]::Open($File, [IO.FileMode]::CreateNew)
        try {
            $buffer = New-Object byte[] 65536
            while (($n = $inputStream.Read($buffer,0,$buffer.Length)) -gt 0) {
                if ($outputStream.Length + $n -gt $Limit) { throw "Oversized file at $Url" }
                $outputStream.Write($buffer,0,$n)
            }
        } finally { $outputStream.Dispose(); $inputStream.Dispose() }
    } finally { $response.Dispose() }
    if ($Hash -and (Get-LabplusDigest $File) -ne $Hash) { throw "Checksum mismatch for $Url" }
}

function Find-LabplusNode {
    $system = Get-Command node.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($system) {
        $version = & $system.Source --version
        if ($LASTEXITCODE -eq 0 -and $version -match '^v(\d+)\.' -and [int]$Matches[1] -ge 24) { return $system.Source }
    }
    $arch = if ($env:PROCESSOR_ARCHITEW6432) { $env:PROCESSOR_ARCHITEW6432 } else { $env:PROCESSOR_ARCHITECTURE }
    # SHA-256 from https://nodejs.org/dist/v24.24.0/SHASUMS256.txt
    $release = 'v24.24.0'
    switch ($arch) {
        'AMD64' { $platform = 'win-x64'; $hash = '48d1892809ac34d21aed7b21b3fbf6d6a4273b34a6637215e02f2d8fcefcb38e' }
        'ARM64' { $platform = 'win-arm64'; $hash = 'd195496fd982b3eb399836039a4e94a110c887aa500d33ac3e4c0a4f347de096' }
        default { throw 'Use Windows x64 or ARM64.' }
    }
    $bin = Join-Path $root "runtime\$release\$platform\node.exe"
    if (!(Test-Path -LiteralPath $bin)) {
        Write-Host "Downloading verified portable Node.js $release ($platform)..."
        $download = Join-Path $stage 'node.exe'
        Receive-LabplusFile "https://nodejs.org/dist/$release/$platform/node.exe" $download 160MB $hash
        [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($bin)) | Out-Null
        [IO.File]::Move($download,$bin)
    }
    if ((Get-LabplusDigest $bin) -ne $hash) { throw "Invalid private runtime: $bin" }
    if ((& $bin --version) -ne $release) { throw 'Portable runtime version mismatch' }
    return $bin
}

$tar = Join-Path $env:SystemRoot 'System32\tar.exe'
if (!(Test-Path -LiteralPath $tar)) { throw 'Windows tar.exe is required. Use a current Windows 10/11 system.' }
$stage = Join-Path $root ('setup-' + [guid]::NewGuid().ToString('N'))
[IO.Directory]::CreateDirectory($stage) | Out-Null
$oldTls = [Net.ServicePointManager]::SecurityProtocol
try {
    [Net.ServicePointManager]::SecurityProtocol = $oldTls -bor [Net.SecurityProtocolType]::Tls12
    $node = Find-LabplusNode
    if ($Action -eq 'install') {
        $manifest = Join-Path $stage 'latest.json'
        Receive-LabplusFile "$BaseUrl/plugin/latest.json" $manifest 16KB ''
        $info = Get-Content -LiteralPath $manifest -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($info.name -cne '@labplus/plugin' -or $info.version -cnotmatch '^[0-9]+\.[0-9]+\.[0-9]+$' -or
            $info.file -cne "labplus-plugin-$($info.version).tgz" -or $info.sha256 -cnotmatch '^[0-9a-f]{64}$' -or
            $info.bytes -lt 1 -or $info.bytes -gt 64MB) { throw 'Invalid plugin manifest' }
        $archive = Join-Path $stage 'plugin.tgz'
        Receive-LabplusFile "$BaseUrl/plugin/$($info.file)" $archive $info.bytes $info.sha256
        if ((Get-Item -LiteralPath $archive).Length -ne $info.bytes) { throw 'Incorrect package length' }
        & $tar -xzf $archive -C $stage
        if ($LASTEXITCODE -ne 0) { throw 'Cannot extract plugin' }
        $meta = Get-Content -LiteralPath (Join-Path $stage 'package\package.json') -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($meta.name -cne $info.name -or $meta.version -cne $info.version) { throw 'Plugin identity mismatch' }
        $entry = Join-Path $stage 'package\bin\labplus.mjs'
        $arguments = @('install',$Client,'--base-url',$BaseUrl)
        if ($Client -eq 'workbuddy') { $arguments += '--configure-workbuddy' }
        & $node $entry @arguments
    } else {
        $entry = Join-Path $active.dir 'bin\labplus.mjs'
        & $node $entry $Action $Client
    }
    if ($LASTEXITCODE -ne 0) { throw "Labplus $Action failed" }
} finally {
    [Net.ServicePointManager]::SecurityProtocol = $oldTls
    if ([IO.Path]::GetDirectoryName($stage) -eq $root.TrimEnd('\') -and [IO.Path]::GetFileName($stage) -match '^setup-[0-9a-f]{32}$') {
        Remove-Item -LiteralPath $stage -Recurse -Force
    }
}
