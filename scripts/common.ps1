# Dot-sourced by the other scripts: settings plus shared helpers.
. "$PSScriptRoot\config.ps1"

# Agent shells and hardened setups define this. It stops cmd.exe from running programs in the current directory, which
# breaks vcvars64.bat's own vswhere lookup; waf then reports that MSVC was not found.
Remove-Item Env:\NoDefaultCurrentDirectoryInExePath -ErrorAction SilentlyContinue
$env:PYTHONIOENCODING = "utf-8"   # compiler output is localised; redirected Python output would fail otherwise
if ($env:VULKAN_SDK) { $env:VULKAN_SDK = $env:VULKAN_SDK.Trim() }

function Need([string]$Command) {
  if (-not (Get-Command $Command -ErrorAction SilentlyContinue)) { throw "Missing tool: $Command (see docs\development\WINDOWS_SETUP.md)" }
}

# Run a native program and stop the script if it fails.
function Invoke-Checked([string]$What, [scriptblock]$Command) {
  & $Command
  if ($LASTEXITCODE -ne 0) { throw "$What failed (exit code $LASTEXITCODE)" }
}

# Identifies the source of the path tracing library: its commit and our patches. build_rtgl1.ps1 leaves it beside the result.
function Get-RtglStamp {
  $patches = Get-ChildItem "$PSScriptRoot\..\patches\rtgl1\*.patch" | Sort-Object Name | ForEach-Object { (Get-FileHash $_.FullName -Algorithm SHA256).Hash }
  (@($RtglCommit) + $patches) -join " "
}

function Find-VisualStudio {
  $vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
  if (-not (Test-Path $vswhere)) { return $null }
  & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
}

# Import the x64 compiler environment into this process. Also puts Visual Studio's own CMake and Ninja on PATH.
function Enter-VisualStudio {
  if ($env:VSCMD_ARG_TGT_ARCH -eq "x64" -and (Get-Command cl -ErrorAction SilentlyContinue)) { return }
  $vs = Find-VisualStudio
  if (-not $vs) { throw "No Visual Studio with the C++ x64 tools found (see docs\development\WINDOWS_SETUP.md)" }
  $vcvars = Join-Path $vs "VC\Auxiliary\Build\vcvars64.bat"
  cmd /c "`"$vcvars`" >nul 2>&1 && set" | ForEach-Object {
    if ($_ -match '^([^=]+)=(.*)$') { Set-Item -LiteralPath "Env:\$($Matches[1])" -Value $Matches[2] }
  }
  if (-not (Get-Command cl -ErrorAction SilentlyContinue)) { throw "vcvars64.bat did not provide the compiler: $vcvars" }
  Write-Host "Visual Studio $env:VSCMD_VER at $vs"
}
