# Copy the built files into the runnable folder and write its launchers. Existing saves and configs are kept.
param([string]$GameDir, [string]$RunDir)
$given = @{} + $PSBoundParameters
. "$PSScriptRoot\common.ps1"
if ($given.GameDir) { $GameDir = $given.GameDir }
if ($given.RunDir)  { $RunDir  = $given.RunDir }
$ErrorActionPreference = "Stop"
# The ORIGINAL game folder is only ever READ (engine -rodir). Everything the engine writes (configs, saves, logs)
# goes to $RunDir\rewolf. Nothing is copied from or written into the original folder.
# No folder set: ask once and remember it. Without a console to ask in, stop and say how to set it.
function Test-GameDir([string]$dir) { $dir -and (Test-Path -LiteralPath "$dir\rewolf") }
$asked = $false
if (-not $GameDir) {
  Write-Host "`nWhere is Gunman Chronicles installed? This is the folder that contains 'rewolf'."
  Write-Host "Type or paste the path. Leave empty to cancel."
  while (-not (Test-GameDir $GameDir)) {
    try { $answer = Read-Host "Game folder" } catch { $answer = "" }   # throws in a non-interactive shell
    if (-not $answer) { throw "Game folder not set. Set `$GameDir in scripts\config.local.ps1 (see config.local.example.ps1) or pass -GameDir." }
    $GameDir = $answer.Trim().Trim('"', "'")
    # Accept the rewolf folder itself too.
    if ((Split-Path $GameDir -Leaf) -eq "rewolf") { $GameDir = Split-Path $GameDir -Parent }
    if (-not (Test-GameDir $GameDir)) { Write-Host "No 'rewolf' folder in: $GameDir" -ForegroundColor Yellow }
  }
  $asked = $true
}
if (-not (Test-GameDir $GameDir)) { throw "Game folder not found: $GameDir\rewolf  (fix `$GameDir in scripts\config.local.ps1 or pass -GameDir)" }
# The launchers need a full path, and a trailing backslash would escape the closing quote ("D:\" for a drive root).
$GameDir = (Resolve-Path -LiteralPath $GameDir).ProviderPath.TrimEnd('\')
if ($GameDir.EndsWith(':')) { $GameDir += "\." }
if ($asked) {
  $local = Join-Path $PSScriptRoot "config.local.ps1"
  $lines = @(if (Test-Path -LiteralPath $local) { Get-Content -LiteralPath $local })
  $lines += "`$GameDir = '$($GameDir.Replace("'", "''"))'"
  Set-Content -LiteralPath $local $lines -Encoding UTF8
  Write-Host "Saved in $local"
}
New-Item -ItemType Directory -Force $RunDir | Out-Null
foreach ($f in "$BuildDir\engine\xash.dll", "$BuildDir\x64\bin\Release\gunman.dll", "$BuildDir\x64\bin\Release\client.dll") {
  if (-not (Test-Path $f)) { throw "Not built yet: $f (run scripts\build.ps1 -Target all)" }
}
# Engine, renderer, menu, SDL2.dll and shaders. ref_vk loads *.spv and rt.meat by bare name, so they belong in the run folder root.
Copy-Item "$BuildDir\engine\*" $RunDir -Force

$rw = Join-Path $RunDir "rewolf"
New-Item -ItemType Directory -Force "$rw\dlls","$rw\cl_dlls" | Out-Null

# 64-bit engine names game libraries <name>_amd64.dll (library_suffix). Find the server dll name the game declares.
$base = "gunman"
foreach ($f in "gameinfo.txt","liblist.gam") {
  $p = Join-Path "$GameDir\rewolf" $f
  if (Test-Path -LiteralPath $p) {
    $m = Select-String -LiteralPath $p -Pattern '^\s*gamedll\s+"?([^"\r\n]+)"?' | Select-Object -First 1
    if ($m) { $base = [IO.Path]::GetFileNameWithoutExtension($m.Matches[0].Groups[1].Value.Trim()); Write-Host "gamedll from ${f}: $($m.Matches[0].Groups[1].Value.Trim()) -> base '$base'"; break }
  }
}
Copy-Item "$BuildDir\x64\bin\Release\gunman.dll" "$rw\dlls\${base}_amd64.dll" -Force
Copy-Item "$BuildDir\x64\bin\Release\client.dll" "$rw\cl_dlls\client_amd64.dll" -Force

# Labels for the engine menu. It expects a Half-Life localisation file, which this game does not ship.
New-Item -ItemType Directory -Force "$rw\resource" | Out-Null
Copy-Item "$Root\src\compat\menu_strings_english.txt" "$rw\resource\rewolf_english.txt" -Force

# The game's own default keys. The engine would otherwise use its built-in ones, which lack WASD, use, reload and flashlight.
# Left to the engine: ESCAPE and F10 (the original commands do not exist there) and the console keys.
$defaults = Join-Path "$GameDir\rewolf" "gfx\shell\kb_def.lst"
if (-not (Test-Path -LiteralPath $defaults)) { throw "Default key list not found: $defaults" }
$binds = Get-Content -LiteralPath $defaults | ForEach-Object {
  if ($_ -match '^\s*"([^"]+)"\s+"([^"]+)"' -and $Matches[1] -notin 'ESCAPE', 'F10', '~', '`') { 'bind "{0}" "{1}"' -f $Matches[1], $Matches[2] }
}
# Mouse look (+mlook) is on by default in the original; the engine saves it with the other controls.
Set-Content "$rw\original_binds.cfg" (@($binds) + '+mlook') -Encoding ASCII

# ref_vk reads rt_force_disable early in R_VkInit(), BEFORE command-line +commands run. The renderer's own cvars live in vk.cfg
# (exec'd by R_Init_Video_ just before the device is created); video.cfg is exec'd before the cvar exists ("Unknown command"), so it must NOT be used.
# The launcher only replaces that ONE line of vk.cfg (everything else the engine saved there is kept).
# First launch only: window size and default keys. Afterwards video and control changes made in the menus are saved and kept.
function New-Launcher([string]$rt, [string]$title) {
$gameArg = $GameDir.Replace('%', '%%')
@"
@echo off
cd /d "%~dp0"
rem $title. Original game folder is read-only (-rodir); engine log -> engine.log.
if not exist rewolf mkdir rewolf
set FIRSTARGS=
if not exist rewolf\.first_run set FIRSTARGS=-windowed -width 1280 -height 720 +exec original_binds.cfg
if not exist rewolf\.first_run echo done> rewolf\.first_run
if exist rewolf\vk.cfg findstr /v /b /c:"rt_force_disable" rewolf\vk.cfg > rewolf\vk.cfg.tmp
if not exist rewolf\vk.cfg.tmp echo // vk.cfg> rewolf\vk.cfg.tmp
>> rewolf\vk.cfg.tmp echo rt_force_disable "$rt"
move /y rewolf\vk.cfg.tmp rewolf\vk.cfg > nul
xash3d.exe -rodir "$gameArg" -game rewolf -ref vk %FIRSTARGS% -log %*
set RC=%errorlevel%
if "%RC%"=="0" exit /b 0
echo.
echo Game exited with code %RC%. See engine.log in this folder.
pause
"@
}
Set-Content "$RunDir\play_vulkan.bat" (New-Launcher "0" "Vulkan, ray tracing ON if the GPU supports it") -Encoding Oem
# Raster (non-ray-traced): RT needs per-map .rad light files that Gunman lacks ("The map will be completely black").
Set-Content "$RunDir\play_vulkan_raster.bat" (New-Launcher "1" "Vulkan, plain raster (ray tracing force-disabled)") -Encoding Oem
Write-Host "Staged $RunDir  (game data: $GameDir read-only)"
Get-ChildItem "$rw\dlls","$rw\cl_dlls" | ForEach-Object { Write-Host ("  {0}  {1:N0} bytes" -f $_.FullName, $_.Length) }
