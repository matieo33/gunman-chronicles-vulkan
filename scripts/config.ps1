# Project settings: pinned dependencies and paths. Machine-specific values go in config.local.ps1 (ignored by Git),
# which is read last and can override anything below.

# Engine. Read docs/project/DEPENDENCIES.md before changing the commit: the patches must still apply.
$EngineRepo   = "https://github.com/w23/xash3d-fwgs.git"
$EngineBranch = "vulkan"
$EngineCommit = "c3c8dad5dbc6e5942636ef1e25ba92fdd6a1b590"

# SDL2 development package for Visual C++
$SdlVersion   = "2.32.10"
$SdlSha256    = "af347939395a58b365846aaea27391e69f9ec9d4dd650d6ac40802159b418a6e"

# FFmpeg (LGPL shared build from BtbN/FFmpeg-Builds) for the intro videos. A month-end release, which that project keeps.
$FfmpegRelease = "autobuild-2026-11-30-12-45"
$FfmpegName    = "ffmpeg-n8.1.3-1018-g945159fc5b-win64-lgpl-shared-8.1"
$FfmpegSha256  = "ee25bbe9f737686b2184ff119cada3f3db3371e73d9a5839c63feaee84537d4e"

$Root      = Split-Path -Parent $PSScriptRoot
$EngineDir = Join-Path $Root "external\xash3d-fwgs"
$SdlDir    = Join-Path $Root "external\SDL2"
$FfmpegDir = Join-Path $Root "external\ffmpeg"
$BuildDir  = Join-Path $Root "build"
$RunDir    = Join-Path $Root "run"

# Retail game install (the folder that contains rewolf\). Only ever read. The game can be anywhere: if this is empty,
# stage.ps1 uses gamedata\ inside the project if the game is there, and otherwise asks and saves the answer in config.local.ps1.
$GameDir   = ""

$local = Join-Path $PSScriptRoot "config.local.ps1"
if (Test-Path $local) { . $local }
