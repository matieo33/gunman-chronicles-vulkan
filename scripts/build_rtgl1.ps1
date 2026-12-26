# Build RayTracedGL1, the path tracing library behind ref_rt, and collect what the game needs in build\rtgl1\dist.
param([ValidateSet("release","debug")][string]$Type = "release")
. "$PSScriptRoot\common.ps1"
$ErrorActionPreference = "Stop"
Need python; Need git
Enter-VisualStudio
if (-not $env:VULKAN_SDK) { throw "VULKAN_SDK is not set (install the LunarG Vulkan SDK and open a new shell)" }
if (-not (Test-Path "$RtglDir\Source\External\NRD\CMakeLists.txt")) { throw "RayTracedGL1 not found in $RtglDir (run scripts\fetch_deps.ps1)" }

Invoke-Checked "Applying patches" { python -I "$PSScriptRoot\patches.py" apply $RtglDir }

$out = Join-Path $BuildDir "rtgl1"
$bin = Join-Path $out $Type
$dist = Join-Path $out "dist"
Remove-Item "$dist\source.txt" -ErrorAction SilentlyContinue   # written again when everything below has worked
New-Item -ItemType Directory -Force $bin, "$dist\bin", "$dist\rt\shaders" | Out-Null

$ErrorActionPreference = "Continue"   # Windows PowerShell turns redirected stderr lines into errors
Invoke-Checked "Compiling the RayTracedGL1 shaders" { python -I "$PSScriptRoot\rtgl1_shaders.py" $RtglDir "$dist\rt\shaders" }

# The library's shaders are built above, its examples are not needed, and the developer window would add a second one.
$dlss = if (Test-Path "$RtglDir\Source\External\DLSS\include\nvsdk_ngx.h") { "ON" } else { "OFF" }
$config = @("-S", $RtglDir, "-B", $bin, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=$(if ($Type -eq 'debug') { 'RelWithDebInfo' } else { 'Release' })",
  "-DRG_WITH_SHADERS=OFF", "-DRG_WITH_EXAMPLES=OFF", "-DRG_WITH_DEVMODE=OFF", "-DRG_WITH_AMD_FSR3=ON", "-DRG_WITH_NVIDIA_NRD=ON", "-DRG_WITH_NVIDIA_DLSS=$dlss",
  "-DNRI_ENABLE_DEBUG_NAMES_AND_ANNOTATIONS=OFF", "-DNRI_ENABLE_VALIDATION_SUPPORT=OFF", "-Wno-dev")
Invoke-Checked "RayTracedGL1 configure" { cmake @config }
Invoke-Checked "RayTracedGL1 build" { cmake --build $bin --target RayTracedGL1 }

# NVIDIA's DLLs are only needed on its cards; the library checks for them when it starts.
$need = @("RayTracedGL1.dll", "NRI.dll", "amd_fidelityfx_loader_vk.dll", "amd_fidelityfx_upscaler_vk.dll", "amd_fidelityfx_framegeneration_vk.dll")
if ($dlss -eq "ON") { $need += "nvngx_dlss.dll" }
Copy-Item ($need | ForEach-Object { Join-Path $bin $_ }) "$dist\bin" -Force -ErrorAction Stop
Copy-Item "$bin\RayTracedGL1.lib" $dist -Force -ErrorAction Stop
Copy-Item "$RtglDir\Tools\BlueNoise_LDR_RGBA_128.ktx2" "$dist\rt" -Force -ErrorAction Stop
Invoke-Checked "Making the water waves" { python -I "$PSScriptRoot\rt_water_normal.py" "$dist\rt\WaterNormal_n.ktx2" }
Set-Content "$dist\source.txt" (Get-RtglStamp) -Encoding Ascii
Write-Host "RayTracedGL1: $($need.Count) libraries in $dist\bin (DLSS: $dlss)"
