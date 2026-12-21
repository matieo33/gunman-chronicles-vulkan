# Shared settings. Dot-source from the other scripts.
$Root        = Split-Path -Parent $PSScriptRoot
$DecompRoot  = "D:\Projects\sdk-decomps-gunman-chronicles"
$EngineRepo  = "https://github.com/w23/xash3d-fwgs.git"
$EngineBranch= "vulkan"
# Commit the plan was written against (branch tip on 2026-12-20). Change to track newer work.
$EngineCommit= "c3c8dad5dbc6e5942636ef1e25ba92fdd6a1b590"
$EngineDir   = Join-Path $Root "src\xash3d-fwgs-vk"
$BuildDir    = Join-Path $Root "build"
$RunDir      = Join-Path $Root "run"
function Need($cmd) { if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) { throw "Missing tool: $cmd" } }

if ($env:VULKAN_SDK) { $env:VULKAN_SDK = $env:VULKAN_SDK.Trim() }
