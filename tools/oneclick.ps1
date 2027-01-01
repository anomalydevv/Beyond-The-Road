$ErrorActionPreference = "Stop"
Set-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
$version = (Get-Content game/version.py | Select-String '^VERSION = "([0-9.]+)"').Matches[0].Groups[1].Value
$zip = ".dustbound-dev\Dustbound-$version-Okul-Windows.zip"
$exe = ".dustbound-dev\Dustbound-$version.exe"
if (!(Test-Path -LiteralPath $zip)) { throw "Run python -m tools.dev --paket first." }
$compiler = "$env:SystemRoot\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
& $compiler /nologo /target:winexe /platform:x64 /codepage:65001 /optimize+ /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll /r:System.Windows.Forms.dll "/resource:$zip,Dustbound.zip" "/out:$exe" tools\DustboundLauncher.cs
if ($LASTEXITCODE) { throw "Launcher build failed." }
Get-Item -LiteralPath $exe

$asset = @{
    name = Split-Path $zip -Leaf
    state = "uploaded"
    size = (Get-Item -LiteralPath $zip).Length
    digest = "sha256:" + (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant()
    browser_download_url = "https://github.com/anomalydevv/Beyond-The-Road/releases/download/v$version/$(Split-Path $zip -Leaf)"
}
@{tag_name = "v$version"; assets = @($asset)} | ConvertTo-Json -Depth 4 | Set-Content -Encoding ascii .dustbound-dev/Dustbound-update.json
