# First-time setup: install missing tools with winget (needs administrator rights), fetch dependencies, build and stage.
. "$PSScriptRoot\common.ps1"
function Update-Environment {
  $env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User")
  $sdk = [Environment]::GetEnvironmentVariable("VULKAN_SDK","Machine")
  if ($sdk) { $env:VULKAN_SDK = $sdk.Trim() }
}
function Install-Package([string]$Id, [string[]]$Extra = @()) {
  Write-Host "Installing $Id"
  winget install -e --id $Id --accept-package-agreements --accept-source-agreements --silent @Extra
  Update-Environment
}
Update-Environment
if (-not (Get-Command git -ErrorAction SilentlyContinue))    { Install-Package Git.Git }
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Install-Package Python.Python.3.12 }
if (-not (Find-VisualStudio)) {
  Install-Package Microsoft.VisualStudio.2022.BuildTools @("--override", "--quiet --wait --norestart --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended")
}
if (-not $env:VULKAN_SDK) { Install-Package KhronosGroup.VulkanSDK }

try { & "$PSScriptRoot\fetch_deps.ps1" } catch { Write-Host "SETUP FAILED: $_" -ForegroundColor Red; exit 1 }
& "$PSScriptRoot\build.ps1" -Target all
exit $LASTEXITCODE
