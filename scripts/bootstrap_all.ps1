# Installs missing tools via winget, then runs scripts 00-03. Log: ..\logs\bootstrap.log
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
New-Item -ItemType Directory -Force "$Root\logs" | Out-Null
Start-Transcript -Path "$Root\logs\bootstrap.log" -Force
function Refresh-Env {
  $m=[Environment]::GetEnvironmentVariable("Path","Machine"); $u=[Environment]::GetEnvironmentVariable("Path","User")
  $env:Path="$m;$u"
  foreach($n in "VULKAN_SDK"){ $v=[Environment]::GetEnvironmentVariable($n,"Machine"); if($v){ Set-Item "env:$n" $v } }
}
function Ensure($cmd,$id,$extra=@()) {
  Refresh-Env
  if (Get-Command $cmd -ErrorAction SilentlyContinue) { Write-Host "have $cmd"; return }
  Write-Host "installing $id"
  winget install -e --id $id --accept-package-agreements --accept-source-agreements --silent @extra
  Refresh-Env
}
Ensure git    Git.Git
Ensure cmake  Kitware.CMake
Ensure python Python.Python.3.12
Refresh-Env
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$vs = if (Test-Path $vswhere) { & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath } else { $null }
if (-not $vs) {
  Write-Host "installing VS 2022 Build Tools (large)"
  winget install -e --id Microsoft.VisualStudio.2022.BuildTools --accept-package-agreements --accept-source-agreements --silent --override "--quiet --wait --norestart --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"
  $vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
}
if (-not $env:VULKAN_SDK) {
  Write-Host "installing Vulkan SDK"
  winget install -e --id KhronosGroup.VulkanSDK --accept-package-agreements --accept-source-agreements --silent
  Refresh-Env
}
Write-Host "VS=$vs  VULKAN_SDK=$env:VULKAN_SDK"
if (-not $vs) { Write-Host "STOP: no VS C++ tools"; Stop-Transcript; exit 1 }
# Run the real scripts inside a VS x64 environment
$vcvars = Join-Path $vs "VC\Auxiliary\Build\vcvars64.bat"
$cmd = "`"$vcvars`" && set `"VULKAN_SDK=$env:VULKAN_SDK`"&& powershell -NoProfile -ExecutionPolicy Bypass -Command `"cd '$PSScriptRoot'; .\00_check_tools.ps1; .\01_fetch_engine.ps1; .\01b_fetch_sdl2.ps1; .\02_build_engine.ps1; .\03_build_game_dlls.ps1`""
cmd /c $cmd
Write-Host "BOOTSTRAP FINISHED"
Stop-Transcript
