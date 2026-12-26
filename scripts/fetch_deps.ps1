# Fetch the pinned engine, the path tracer, SDL2 and FFmpeg into external\, then apply the patches. Does nothing for parts already present.
. "$PSScriptRoot\common.ps1"
$ErrorActionPreference = "Stop"
Need git; Need python

if (-not (Test-Path "$EngineDir\.git")) {
  New-Item -ItemType Directory -Force (Split-Path $EngineDir) | Out-Null
  Invoke-Checked "git clone" { git clone --branch $EngineBranch $EngineRepo $EngineDir }
}
$head = git -C $EngineDir rev-parse HEAD
if ($head -ne $EngineCommit) {
  git -C $EngineDir cat-file -e "$EngineCommit^{commit}" 2>$null
  if ($LASTEXITCODE -ne 0) { Invoke-Checked "git fetch" { git -C $EngineDir fetch origin $EngineBranch } }
  # Fails, without losing anything, if patched files are in the way: see "Updating the engine" in DEPENDENCIES.md
  Invoke-Checked "git checkout" { git -C $EngineDir checkout --detach $EngineCommit }
  Invoke-Checked "git submodule update" { git -C $EngineDir submodule update --init --recursive }
} elseif (-not (Test-Path "$EngineDir\3rdparty\mainui\.git")) {
  Invoke-Checked "git submodule update" { git -C $EngineDir submodule update --init --recursive }
}
Write-Host "Engine at $EngineCommit"

if (-not (Test-Path "$SdlDir\include\SDL.h")) {
  $name = "SDL2-devel-$SdlVersion-VC.zip"
  $tmp = Join-Path $BuildDir "download"
  if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
  New-Item -ItemType Directory -Force $tmp | Out-Null
  [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
  Invoke-WebRequest "https://github.com/libsdl-org/SDL/releases/download/release-$SdlVersion/$name" -OutFile "$tmp\$name" -UseBasicParsing
  $hash = (Get-FileHash "$tmp\$name" -Algorithm SHA256).Hash
  if ($hash -ne $SdlSha256) { throw "SDL2 checksum mismatch: expected $SdlSha256, got $hash" }
  Expand-Archive "$tmp\$name" "$tmp\sdl"
  New-Item -ItemType Directory -Force (Split-Path $SdlDir) | Out-Null
  Move-Item "$tmp\sdl\SDL2-$SdlVersion" $SdlDir
  Remove-Item $tmp -Recurse -Force
}
Write-Host "SDL2 at $SdlDir"

if (-not (Test-Path "$FfmpegDir\include\libavformat\avformat.h")) {
  $name = "$FfmpegName.zip"
  $tmp = Join-Path $BuildDir "download"
  if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
  New-Item -ItemType Directory -Force $tmp | Out-Null
  [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
  Invoke-WebRequest "https://github.com/BtbN/FFmpeg-Builds/releases/download/$FfmpegRelease/$name" -OutFile "$tmp\$name" -UseBasicParsing
  $hash = (Get-FileHash "$tmp\$name" -Algorithm SHA256).Hash
  if ($hash -ne $FfmpegSha256) { throw "FFmpeg checksum mismatch: expected $FfmpegSha256, got $hash" }
  Expand-Archive "$tmp\$name" "$tmp\ffmpeg"
  New-Item -ItemType Directory -Force (Split-Path $FfmpegDir) | Out-Null
  Move-Item "$tmp\ffmpeg\$FfmpegName" $FfmpegDir
  Remove-Item $tmp -Recurse -Force
}
Write-Host "FFmpeg at $FfmpegDir"

# A checkout of one commit with only the listed paths. Files of other paths are never downloaded.
function Get-SparseRepo([string]$Repo, [string]$Commit, [string]$Dir, [string[]]$Paths) {
  if ((Test-Path "$Dir\.git") -and (git -C $Dir rev-parse HEAD 2>$null) -eq $Commit) { return }
  if (-not (Test-Path "$Dir\.git")) {
    New-Item -ItemType Directory -Force $Dir | Out-Null
    Invoke-Checked "git init" { git -C $Dir init -q }
    Invoke-Checked "git remote add" { git -C $Dir remote add origin $Repo }
    # the patch tool compares bytes
    Invoke-Checked "git config" { git -C $Dir config core.autocrlf false }
  }
  Invoke-Checked "git sparse-checkout" { git -C $Dir sparse-checkout set --no-cone @Paths }
  Invoke-Checked "git fetch" { git -C $Dir fetch --depth 1 --filter=blob:none origin $Commit }
  Invoke-Checked "git checkout" { git -C $Dir checkout -q --detach $Commit }
}

# ref_rt's own C files come from Xash-RT Improved.
Get-SparseRepo $XashRtRepo $XashRtCommit $XashRtDir @("/ref/gl/*")
Write-Host "Xash-RT Improved at $XashRtCommit"

if (-not (Test-Path "$RtglDir\.git")) { Invoke-Checked "git clone" { git clone --branch $RtglBranch $RtglRepo $RtglDir } }
if ((git -C $RtglDir rev-parse HEAD) -ne $RtglCommit) {
  Invoke-Checked "git fetch" { git -C $RtglDir fetch origin $RtglBranch }
  Invoke-Checked "git checkout" { git -C $RtglDir checkout --detach $RtglCommit }
}
Invoke-Checked "git submodule update" { git -C $RtglDir submodule update --init --recursive -- Source }
# Headers of Streamline: the library does not compile without them.
Get-SparseRepo "https://github.com/NVIDIA-RTX/Streamline.git" $StreamlineCommit "$RtglDir\Source\External\Streamline" @("/include/", "/license*")
if ($WithDlss) {
  Get-SparseRepo "https://github.com/NVIDIA/DLSS.git" $DlssCommit "$RtglDir\Source\External\DLSS" @("/include/", "/lib/Windows_x86_64/x64/nvsdk_ngx_d.lib", "/lib/Windows_x86_64/rel/nvngx_dlss.dll", "/LICENSE*")
}
Write-Host "RayTracedGL1 at $RtglCommit"

Invoke-Checked "Applying patches" { python -I "$PSScriptRoot\patches.py" apply $EngineDir }
Invoke-Checked "Applying patches to RayTracedGL1" { python -I "$PSScriptRoot\patches.py" apply $RtglDir }
