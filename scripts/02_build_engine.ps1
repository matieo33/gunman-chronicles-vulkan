. "$PSScriptRoot\config.ps1"; Need python
if (-not $env:VULKAN_SDK) { throw "VULKAN_SDK not set" }
$glslc = Get-ChildItem $env:VULKAN_SDK -Recurse -Filter glslc.exe -ErrorAction SilentlyContinue | Select-Object -First 1
if ($glslc) { $env:Path = "$($glslc.DirectoryName);$env:Path"; Write-Host "glslc: $($glslc.FullName)" }
else { Write-Host "glslc.exe NOT FOUND under $env:VULKAN_SDK"; Get-ChildItem $env:VULKAN_SDK | Select-Object -ExpandProperty Name }
python -I "$PSScriptRoot\patch_engine.py" "$EngineDir"
python -I "$PSScriptRoot\patch_engine_remake.py" "$EngineDir" "$Root\patches"
if ($LASTEXITCODE -ne 0) { Write-Host "ENGINE PATCHES FAILED (see PATCH FAILED line above) - nothing was built"; exit 1 }
Push-Location $EngineDir
# --64bits is required: upstream defaults to 32-bit on Windows. -T release for speed; use 'debug' for validation work.
python .\waf configure -T release --64bits --sdl2="$Root\third_party\SDL2"
python .\waf build
if ($LASTEXITCODE -ne 0) { Pop-Location; Write-Host "ENGINE BUILD FAILED (see errors above) - not staging, run\ still has the previous engine"; exit 1 }
$out = Join-Path $BuildDir "engine"
New-Item -ItemType Directory -Force $out | Out-Null
# waf puts outputs under build\ ; gather the ones we need
Get-ChildItem .\build -Recurse -Include xash.dll,xash3d.exe,ref_vk.dll,menu.dll,filesystem_stdio.dll,SDL2.dll,*.spv |
  ForEach-Object { Copy-Item $_.FullName $out -Force; Write-Host "  $($_.Name)" }
Pop-Location
