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
# run\ has a rewolf folder too (saves and settings), so look for the file that only a game install has.
function Test-GameDir([string]$dir) { $dir -and ((Test-Path -LiteralPath "$dir\rewolf\liblist.gam") -or (Test-Path -LiteralPath "$dir\rewolf\gameinfo.txt")) }
$asked = $false
# A copy of the game in gamedata\ inside the project (ignored by Git) is used when no other folder is set.
if (-not $GameDir -and (Test-GameDir "$Root\gamedata")) { $GameDir = "$Root\gamedata"; Write-Host "Using the game in $GameDir" }
if (-not $GameDir) {
  Write-Host "`nWhere is Gunman Chronicles installed? This is the folder that contains 'rewolf'."
  Write-Host "Type or paste the path. Leave empty to cancel."
  while (-not (Test-GameDir $GameDir)) {
    try { $answer = Read-Host "Game folder" } catch { $answer = "" }   # throws in a non-interactive shell
    if (-not $answer) { throw "Game folder not set. Set `$GameDir in scripts\config.local.ps1 (see config.local.example.ps1) or pass -GameDir." }
    $GameDir = $answer.Trim().Trim('"', "'")
    # Accept the rewolf folder itself too.
    if ((Split-Path $GameDir -Leaf) -eq "rewolf") { $GameDir = Split-Path $GameDir -Parent }
    if (-not (Test-GameDir $GameDir)) { Write-Host "No game in: $GameDir  (expected rewolf\liblist.gam)" -ForegroundColor Yellow }
  }
  $asked = $true
}
if (-not (Test-GameDir $GameDir)) { throw "Game folder not found: $GameDir\rewolf  (fix `$GameDir in scripts\config.local.ps1 or pass -GameDir)" }
# A trailing backslash would escape the closing quote ("D:\" for a drive root).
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
# Engine, the renderers, menu, SDL2.dll and Vulkan shaders. ref_vk loads *.spv and rt.meat by bare name, so they belong in the run folder root.
Copy-Item "$BuildDir\engine\*" $RunDir -Force
# The path tracer's shaders and data. Its libraries lie beside xash3d.exe, where Windows and the library itself look for them.
Copy-Item "$BuildDir\engine\rt" $RunDir -Recurse -Force
Copy-Item "$Root\src\compat\rt" $RunDir -Recurse -Force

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

# Labels for the menu. It expects a localisation file, which the retail game does not ship.
New-Item -ItemType Directory -Force "$rw\resource" | Out-Null
Copy-Item "$Root\src\compat\menu_strings_english.txt" "$rw\resource\rewolf_english.txt" -Force
# Subtitles. This copy goes before one in the game folder.
Copy-Item "$Root\src\compat\subtitles.txt" "$rw\subtitles.txt" -Force

# Maps and cameras behind the main menu. Adds the project's own to what the game folder or the player (bgcam_save) already has.
$cams = @(Get-Content "$Root\src\compat\menu_bgcam.txt" | Where-Object { $_.Trim() })
$lists = [ordered]@{ "menu_bgcam.txt" = $cams; "chapterbackgrounds.txt" = @($cams | ForEach-Object { ($_ -split '\s+')[0] } | Select-Object -Unique) }
foreach ($name in $lists.Keys) {
  $own = "$rw\scripts\$name"
  $from = if (Test-Path -LiteralPath $own) { $own } else { "$GameDir\rewolf\scripts\$name" }
  $have = @(if (Test-Path -LiteralPath $from) { Get-Content -LiteralPath $from | Where-Object { $_.Trim() } })
  $add = @($lists[$name] | Where-Object { $have -notcontains $_ })
  if ($add) {
    New-Item -ItemType Directory -Force "$rw\scripts" | Out-Null
    Set-Content -LiteralPath $own ($have + $add) -Encoding ASCII
  }
}

# The intro videos, played by the engine through FFmpeg. The retail list names a valve.avi that Gunman does not ship.
$media = Join-Path "$GameDir\rewolf" "media"
$intro = @("sierra.avi", "rewolf.bik" | Where-Object { Test-Path -LiteralPath (Join-Path $media $_) } | ForEach-Object { "media/$_" })
if ($intro) {
  New-Item -ItemType Directory -Force "$rw\media" | Out-Null
  Set-Content "$rw\media\StartupVids.txt" $intro -Encoding ASCII
}

# devmenu.cfg runs on every launch. The Remake's copy unbinds F2-F10, INS, HOME and END to clear old cheat keys and binds F1,
# which threw away whatever the player had bound to those keys. Run a copy that changes no binds; F1 is bound on the first
# launch only (controls_modern.cfg below) and can be changed in the Controls menu like any other key.
$dev = Join-Path "$GameDir\rewolf" "devmenu.cfg"
if (Test-Path -LiteralPath $dev) {
  Set-Content "$rw\devmenu.cfg" (Get-Content -LiteralPath $dev | Where-Object { $_ -notmatch '^\s*(un)?bind\s' }) -Encoding ASCII
}

# List the debug menu on the Controls page, and keep its key when "Use defaults" is chosen there.
$shell = Join-Path "$GameDir\rewolf" "gfx\shell"
foreach ($list in @{ File = "kb_act.lst"; Line = "`"devmenu`"`t`t`t`t`"Debug menu`"" }, @{ File = "kb_def.lst"; Line = "`"F1`"`t`t`t`"devmenu`"" }) {
  $src = Join-Path $shell $list.File
  if (Test-Path -LiteralPath $src) {
    New-Item -ItemType Directory -Force "$rw\gfx\shell" | Out-Null
    Set-Content "$rw\gfx\shell\$($list.File)" (@(Get-Content -LiteralPath $src | Where-Object { $_ -notmatch 'devmenu' }) + $list.Line) -Encoding ASCII
  }
}

# The soundtrack was on the game CD: maps ask for audio tracks 2 to 12 and the menu played track 12. Rips named "Track N.mp3" in
# the game's media folder are used when present; without them the engine keeps its default playlist.
if (Test-Path -LiteralPath (Join-Path $media "Track 12.mp3")) {
  New-Item -ItemType Directory -Force "$rw\media" | Out-Null
  $playlist = @("blank") + (2..12 | ForEach-Object { "`"Track $_.mp3`"" })
  Set-Content "$rw\media\cdaudio.txt" $playlist -Encoding ASCII
  Copy-Item -LiteralPath (Join-Path $media "Track 12.mp3") "$rw\media\gamestartup.mp3" -Force
  Write-Host "CD soundtrack: playlist and menu music written to $rw\media"
}

# The Remake's controls_modern.cfg still contains the obsolete +attack2/-attack2 key setup. The original file is read-only and shared with
# the Remake, so write a cleaned copy into the run folder (the engine reads $RunDir\rewolf before the read-only game folder).
$ctl = Join-Path "$GameDir\rewolf" "controls_modern.cfg"
if (Test-Path -LiteralPath $ctl) {
  $clean = foreach ($l in Get-Content -LiteralPath $ctl) {
    if ($l -match 'attack2' -and $l.TrimStart().StartsWith('//')) { continue }   # drop the comment about it
    $l -replace ';\s*[+-]attack2', ''
  }
  Set-Content "$rw\controls_modern.cfg" (@($clean) + 'bind "F1" "devmenu"') -Encoding ASCII
  if (Select-String -Path "$rw\controls_modern.cfg" -Pattern 'attack2' -Quiet) { throw "attack2 still present in cleaned controls_modern.cfg" }
  Write-Host "controls_modern.cfg: +attack2 removed (copy in $rw)"
}

# controls_always.cfg: the parts of the controls file that are NOT saved by the engine (aliases, +mlook). Executed on every launch.
# controls_modern.cfg itself (key binds) is executed only on the very first launch; after that the binds you change in the menu
# are saved in config.cfg and must not be overwritten by the launcher.
if (Test-Path "$rw\controls_modern.cfg") {
  $always = @("// generated by scripts/stage.ps1: unsaved parts of the modern controls") +
    (Get-Content "$rw\controls_modern.cfg" | Where-Object { $_ -match '^\s*alias\s' -or $_ -match '^\s*\+mlook' })
  Set-Content "$rw\controls_always.cfg" $always -Encoding ASCII
}

# ref_vk reads rt_force_disable early in R_VkInit(), BEFORE command-line +commands run. The renderer's own cvars live in vk.cfg
# (exec'd by R_Init_Video_ just before the device is created); video.cfg is exec'd before the cvar exists ("Unknown command"), so it must NOT be used.
# The launcher only replaces that ONE line of vk.cfg (everything else the engine saved there is kept).
# First launch only: window size args and the modern key binds. Afterwards video/controls changes made in the menus are saved and kept.
# -quietlog (engine patch): hides chatter/repeats in engine.log and the console; the full output goes to engine_verbose.log. Remove it from the bat for the raw log.
# devmenu.cfg (give* aliases for the F1 menu) is run on every launch because aliases are not saved.
# $renderer is the ref_*.dll suffix. $rt is rt_force_disable and only means something to Vulkan.
# Game and run folder both inside the project: use a relative path, so the launchers survive moving or renaming the project.
$runFull = (Resolve-Path -LiteralPath $RunDir).ProviderPath.TrimEnd('\')
$gameArg = if ((Split-Path $runFull -Parent) -eq $Root -and $GameDir.StartsWith("$Root\", [StringComparison]::OrdinalIgnoreCase)) {
  "%~dp0.." + $GameDir.Substring($Root.Length).Replace('%', '%%')
} else { $GameDir.Replace('%', '%%') }
function New-Launcher([string]$renderer, [string]$title, [string]$rt) {
$ref = if ($renderer) { "-ref $renderer " } else { "" }
# Always written: the video menu can restart any launcher into Vulkan.
$vkCfg = @"

if exist rewolf\vk.cfg findstr /v /b /c:"rt_force_disable" rewolf\vk.cfg > rewolf\vk.cfg.tmp
if not exist rewolf\vk.cfg.tmp echo // vk.cfg> rewolf\vk.cfg.tmp
>> rewolf\vk.cfg.tmp echo rt_force_disable "$rt"
move /y rewolf\vk.cfg.tmp rewolf\vk.cfg > nul
"@
@"
@echo off
cd /d "%~dp0"
rem $title. Original game folder is read-only (-rodir); logs are in the logs folder.
if not exist rewolf mkdir rewolf
set FIRSTARGS=
if not exist rewolf\.first_run set FIRSTARGS=-windowed -width 1280 -height 720 +exec controls_modern.cfg
if not exist rewolf\.first_run echo done> rewolf\.first_run$vkCfg
xash3d.exe -rodir "$gameArg" -game rewolf $ref%FIRSTARGS% -console -dev 2 -log -quietlog +exec controls_always.cfg +exec devmenu.cfg +exec graphics.cfg %*
set RC=%errorlevel%
if "%RC%"=="0" exit /b 0
echo.
echo Game exited with code %RC%. See logs\\engine.log in this folder.
pause
"@
}
Set-Content "$RunDir\play.bat" (New-Launcher "" "Renderer chosen in the video menu" "0") -Encoding Oem
Set-Content "$RunDir\play_opengl.bat" (New-Launcher "gl" "OpenGL" "0") -Encoding Oem
Set-Content "$RunDir\play_vulkan.bat" (New-Launcher "vk" "Vulkan, ray tracing available in the video menu" "0") -Encoding Oem
Set-Content "$RunDir\play_pathtracing.bat" (New-Launcher "rt" "Path tracing renderer (Xash-RT Improved)" "0") -Encoding Oem
# Raster (non-ray-traced): RT needs per-map .rad light files that Gunman lacks ("The map will be completely black").
Set-Content "$RunDir\play_vulkan_raster.bat" (New-Launcher "vk" "Vulkan, plain raster (ray tracing force-disabled)" "1") -Encoding Oem
# Co-op: a dedicated server, which needs no player or window of its own. Its settings are written once and then belong to the user.
if (-not (Test-Path -LiteralPath "$rw\coop.cfg")) {
  Set-Content "$rw\coop.cfg" @"
// Co-op server settings. Written once by scripts/stage.ps1; edit as you like.
hostname "Gunman co-op"
maxplayers 4
coop 1

// 1: the dead respawn in the same level. 0: they watch the others and return in the next level.
coop_respawn 1
// Seconds before a dead player can respawn.
coop_respawn_delay 0
// Respawns per player and level. 0: no limit.
coop_respawn_limit 0
// 1: a player who dies loses a weapon. It stays on the ground for anyone who does not have it.
coop_drop_weapon 0
// How much more monsters withstand for every player after the first. 0.5: half as much again.
coop_monster_health 0.5
// 1: players cannot hurt friendly characters.
coop_protect_friends 1
// 1: a new player gets the kinds of weapons the team has, the first one what the campaign has given so far. 0: nothing.
coop_start_weapons 1
// Weapons nobody can have, with spaces between them, for example "weapon_dml weapon_minigun".
coop_banned_weapons ""

// 1: players can have admin rights ("admin grant <player> <level>"). 0: only this console.
sv_player_admins 1
// 1: everyone may cheat.
coop_cheats 0
// 1: limits how much one player can send.
sv_flood_protect 1
// The campaign waits while nobody is there.
coop_empty_pause 1

// Only for players who know it:
// sv_password "something"
// All commands: type "admin help" here. Full guide: docs/development/SERVER_ADMINISTRATION.md
"@ -Encoding ASCII
}
# -log server: a log of its own, so that a game can run from the same folder. server.cfg of the game is for deathmatch.
@"
@echo off
cd /d "%~dp0"
rem Dedicated co-op server. Another map: play_server.bat rust2a. From the last checkpoint: play_server.bat continue. Settings: rewolf\coop.cfg. Players: connect <address of this PC>
set COOPMAP=%~1
if "%COOPMAP%"=="" set COOPMAP=city1a
set COOPSTART=+map %COOPMAP%
if /i "%COOPMAP%"=="continue" set COOPSTART=+coop_continue
xash3d.exe -dedicated -rodir "$gameArg" -game rewolf -dev 1 -log server +servercfgfile coop.cfg +exec coop.cfg %COOPSTART%
"@ | Set-Content "$RunDir\play_server.bat" -Encoding Oem
# Shortcuts for the co-op page of the menu: host from the game itself, or join by address.
@"
@echo off
cd /d "%~dp0"
rem Host the co-op campaign and play. Another map: coop_host.bat rust2a. From the last checkpoint: coop_host.bat continue. Settings: rewolf\coop.cfg
set COOPMAP=%~1
if "%COOPMAP%"=="" set COOPMAP=city1a
set COOPSTART=+map %COOPMAP%
if /i "%COOPMAP%"=="continue" set COOPSTART=+coop_continue
echo Hosting %COOPMAP%. The other players start coop_join.bat and type one of these addresses:
ipconfig | findstr /c:"IPv4"
call "%~dp0play_vulkan_raster.bat" -nointro +exec coop.cfg %COOPSTART%
"@ | Set-Content "$RunDir\coop_host.bat" -Encoding Oem
@"
@echo off
cd /d "%~dp0"
rem Join a co-op game. Without an address (coop_join.bat 192.168.1.20) it asks for one.
set COOPHOST=%~1
if "%COOPHOST%"=="" set /p COOPHOST=Address of the host: 
if "%COOPHOST%"=="" exit /b 1
call "%~dp0play_vulkan_raster.bat" -nointro +connect %COOPHOST%
"@ | Set-Content "$RunDir\coop_join.bat" -Encoding Oem
Write-Host "Staged $RunDir  (game data: $GameDir read-only)"
Get-ChildItem "$rw\dlls","$rw\cl_dlls" | ForEach-Object { Write-Host ("  {0}  {1:N0} bytes" -f $_.FullName, $_.Length) }
