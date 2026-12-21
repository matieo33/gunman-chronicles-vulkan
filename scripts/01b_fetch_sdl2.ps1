# SDL2 development package (VC) is required on Windows: waf --sdl2=<dir>
. "$PSScriptRoot\config.ps1"
$dest = Join-Path $Root "third_party\SDL2"
if (Test-Path "$dest\include\SDL.h") { Write-Host "SDL2 already at $dest"; return }
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$rels = Invoke-RestMethod "https://api.github.com/repos/libsdl-org/SDL/releases?per_page=40" -Headers @{ "User-Agent" = "gunman64" }
$asset = $null
foreach ($r in $rels) {
  if ($r.tag_name -like "release-2.*" -and -not $r.prerelease) {
    $asset = $r.assets | Where-Object { $_.name -like "SDL2-devel-*-VC.zip" } | Select-Object -First 1
    if ($asset) { break }
  }
}
if (-not $asset) { throw "no SDL2 VC devel zip found" }
Write-Host "Downloading $($asset.name)"
$zip = Join-Path $env:TEMP $asset.name
Invoke-WebRequest $asset.browser_download_url -OutFile $zip -UseBasicParsing
$tmp = Join-Path $env:TEMP "sdl2_extract"; if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
Expand-Archive $zip $tmp
New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
Move-Item (Get-ChildItem $tmp | Select-Object -First 1).FullName $dest
Write-Host "SDL2 at $dest"
