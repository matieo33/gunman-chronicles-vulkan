. "$PSScriptRoot\config.ps1"
$ok = $true
foreach ($t in "git","python","cmake","cl") {
  if (Get-Command $t -ErrorAction SilentlyContinue) { Write-Host "ok   $t" } else { Write-Host "MISSING $t" -ForegroundColor Red; $ok=$false }
}
if ($env:VULKAN_SDK -and (Test-Path $env:VULKAN_SDK)) { Write-Host "ok   VULKAN_SDK=$env:VULKAN_SDK" } else { Write-Host "MISSING VULKAN_SDK (install LunarG SDK, reopen shell)" -ForegroundColor Red; $ok=$false }
if (-not (Test-Path $DecompRoot)) { Write-Host "MISSING decomp tree $DecompRoot" -ForegroundColor Red; $ok=$false }
if ($env:VSCMD_ARG_TGT_ARCH -ne "x64") { Write-Host "WARN: shell is not 'x64 Native Tools' (VSCMD_ARG_TGT_ARCH=$env:VSCMD_ARG_TGT_ARCH)" -ForegroundColor Yellow }
if (-not $ok) { exit 1 }
