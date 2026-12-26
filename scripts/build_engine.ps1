# Build the engine, its renderers and menu with upstream's waf and collect the results in build\engine.
param([ValidateSet("release","debug")][string]$Type = "release")
. "$PSScriptRoot\common.ps1"
$ErrorActionPreference = "Stop"
Need python
Enter-VisualStudio
if (-not $env:VULKAN_SDK) { throw "VULKAN_SDK is not set (install the LunarG Vulkan SDK and open a new shell)" }
if (-not (Test-Path "$env:VULKAN_SDK\Bin\glslc.exe")) { throw "glslc.exe not found in $env:VULKAN_SDK\Bin" }
$env:Path = "$env:VULKAN_SDK\Bin;$env:Path"

Invoke-Checked "Applying patches" { python -I "$PSScriptRoot\patches.py" apply $EngineDir }

if (-not (Test-Path "$FfmpegDir\lib\avformat.lib")) { throw "FFmpeg not found in $FfmpegDir (run scripts\fetch_deps.ps1)" }

$rtgl = Join-Path $BuildDir "rtgl1\dist"
$built = if (Test-Path "$rtgl\source.txt") { Get-Content "$rtgl\source.txt" } else { "" }
if ($built -ne (Get-RtglStamp)) { & "$PSScriptRoot\build_rtgl1.ps1" }

$out = Join-Path $BuildDir "engine"
$ErrorActionPreference = "Continue"   # Windows PowerShell turns redirected stderr lines into errors
Push-Location $EngineDir
try {
  # --64bits is required: upstream defaults to 32-bit on Windows.
  Invoke-Checked "waf configure" { python .\waf configure -T $Type --64bits --sdl2="$SdlDir" --enable-ffmpeg --ffmpeg-dir="$FfmpegDir" --enable-rt --rtgl1-include="$RtglDir\Include" --rtgl1-lib="$rtgl" }
  Invoke-Checked "waf build" { python .\waf build }
} finally { Pop-Location }

New-Item -ItemType Directory -Force $out | Out-Null
$files = @("engine\xash.dll", "game_launch\xash3d.exe", "ref\gl\ref_gl.dll", "ref\vk\ref_vk.dll", "ref\rt\ref_rt.dll", "3rdparty\mainui\menu.dll",
           "filesystem\filesystem_stdio.dll", "ref\vk\shaders\rt.meat") | ForEach-Object { Join-Path "$EngineDir\build" $_ }
$files += Get-ChildItem "$EngineDir\build\ref\vk" -Recurse -Filter *.spv | ForEach-Object { $_.FullName }
$files += Get-ChildItem "$rtgl\bin\*.dll" | ForEach-Object { $_.FullName }
$files += "$SdlDir\lib\x64\SDL2.dll"
# the engine links these; avdevice and avfilter are not used
$files += Get-ChildItem "$FfmpegDir\bin\*" -Include avcodec-*.dll, avformat-*.dll, avutil-*.dll, swresample-*.dll, swscale-*.dll | ForEach-Object { $_.FullName }
$files += "$FfmpegDir\LICENSE.txt"
Copy-Item $files $out -Force -ErrorAction Stop
Copy-Item "$rtgl\rt" $out -Recurse -Force -ErrorAction Stop   # the path tracer's shaders
Write-Host "Engine: $($files.Count) files in $out"
