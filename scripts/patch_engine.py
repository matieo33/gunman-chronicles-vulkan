# Idempotent in-place patches for the pinned xash3d-fwgs-vk checkout (src\xash3d-fwgs-vk). Usage: python -I patch_engine.py <engine_dir>
import sys, os
root = sys.argv[1]
def patch(rel, edits):
    p = os.path.join(root, rel)
    s = open(p, encoding="utf-8", newline="").read()
    crlf = "\r\n" in s
    s = s.replace("\r\n", "\n")
    for marker, old, new in edits:
        if marker in s:
            print("  already patched:", rel, "-", marker); continue
        if old not in s:
            raise SystemExit("PATCH FAILED (anchor not found): %s : %s" % (rel, old[:60]))
        s = s.replace(old, new, 1); print("  patched:", rel, "-", marker)
    if crlf: s = s.replace("\n", "\r\n")
    open(p, "w", encoding="utf-8", newline="").write(s)

patch(r"ref\vk\vulkan\VStaging.c", [
  ("GC_STAGING_1GB",
   "#define DEFAULT_STAGING_SIZE (4*128*1024*1024)",
   "// GC_STAGING_1GB: doubled from 512 MB; map loads queue uploads and the ring is only freed when a frame completes\n#define DEFAULT_STAGING_SIZE (8*128*1024*1024)"),
  ("GC_STAGING_DIAG",
   '\tASSERT(offset != ALO_ALLOC_FAILED && "FIXME: workaround: increase staging buffer size");',
   '\t// GC_STAGING_DIAG: say who asked for what before asserting\n'
   '\tif (offset == ALO_ALLOC_FAILED)\n'
   '\t\tERR("staging exhausted: user=%s request=%u bytes ring size=%u head=%u tail=%u", user->info.name, size,\n'
   '\t\t\tg_staging.buffer_alloc_ring.size, g_staging.buffer_alloc_ring.head, g_staging.buffer_alloc_ring.tail);\n'
   '\tASSERT(offset != ALO_ALLOC_FAILED && "FIXME: workaround: increase staging buffer size");'),
  ("GC_STAGING_2GB",
   "#define DEFAULT_STAGING_SIZE (8*128*1024*1024)",
   "// GC_STAGING_2GB: ray tracing needs more while a map loads (city1a ran out at 1 GB); raster keeps 1 GB, which is known to work\n"
   "#define DEFAULT_STAGING_SIZE ((vk_core.rtx ? 2048u : 1024u) * 1024u * 1024u)"),
  ("GC_STAGING_UNDO2GB",
   "#define DEFAULT_STAGING_SIZE ((vk_core.rtx ? 2048u : 1024u) * 1024u * 1024u)",
   "// GC_STAGING_UNDO2GB: the ring size was not the problem (see GC_RING_STALE_FREE); back to 1 GB\n"
   "#define DEFAULT_STAGING_SIZE (8*128*1024*1024)"),
  ("GC_STAGING_DIAG2",
   '\tif (offset == ALO_ALLOC_FAILED)\n\t\tERR("staging exhausted: user=%s request=%u bytes',
   '\t// GC_STAGING_DIAG2: what each user had locked since the last completed frame\n'
   '\tif (offset == ALO_ALLOC_FAILED) {\n'
   '\t\tint gc_i;\n'
   '\t\tfor( gc_i = 0; gc_i < g_staging.users.count; ++gc_i )\n'
   '\t\t\tERR("staging user %s: %d allocs, %d bytes locked this frame", g_staging.users.items[gc_i].info.name,\n'
   '\t\t\t\tg_staging.users.items[gc_i].stats.allocs, g_staging.users.items[gc_i].stats.size);\n'
   '\t}\n'
   '\tif (offset == ALO_ALLOC_FAILED)\n\t\tERR("staging exhausted: user=%s request=%u bytes'),
])

# Ring allocator bug (found from the RT crash of 2026-12-21 04:27): aloRingFree() trusts the frame tag it is given. After the loading frames
# (two frames in flight, both tagged with the same head) the first free resets head to 0, the second, stale, free then sets tail to the old head
# (7755644) which is BEHIND the live data; the ring then believes everything outside [head, tail) is in use (only ~7 MB free, whatever the ring size).
# A 28 MB light grid upload in the first ray traced frame then failed. Ignore a tag that is newer than head while the ring is not wrapped.
patch(r"ref\vk\std\alolcator.c", [
  ("GC_RING_STALE_FREE",
   "\t// FIXME assert that up_to_pos is valid and within allocated region\n\tif (up_to_pos == ring->head) {\n\t\tring->head = 0;\n\t\tring->tail = ring->size;\n\t} else\n\t\tring->tail = up_to_pos;",
   "\t// GC_RING_STALE_FREE: see patch_engine.py\n\tif (up_to_pos == ring->head) {\n\t\tring->head = 0;\n\t\tring->tail = ring->size;\n\t} else {\n"
   "\t\tconst int not_wrapped = ring->tail == ring->size || ring->head > ring->tail;\n"
   "\t\tif (not_wrapped && up_to_pos > ring->head)\n\t\t\treturn; // stale tag, newer than anything allocated\n"
   "\t\tring->tail = up_to_pos;\n\t}"),
])

# Save/restore: the engine names think/touch/use functions through the DLL's export table. The decomp DLL exports only the
# entity-class entry points, so every other function failed with "Invalid function pointer in entity! Can't find address".
# The engine already has an offset scheme ("ofs:<bytes from pfnGameInit>") that is compiled out; enable it and use it as a fallback.
# Offsets are only valid for the exact gunman DLL build: saves made with one build do not load in another.
patch(r"engine\common\lib_common.c", [
  ("GC_SR_OFFSETS",
   "#ifdef XASH_ALLOW_SAVERESTORE_OFFSETS",
   "#if 1 // GC_SR_OFFSETS: enabled for 64-bit gunman DLL (see patch_engine.py)"),
  ("GC_SR_SIGNED",
   '\tQ_snprintf( sname, MAX_STRING, "ofs:%zu", (size_t)((byte*)function - (byte*)svgame.dllFuncs.pfnGameInit ));\n\tCon_Reportf( "%s: %s\\n", __func__, sname );',
   '\t// GC_SR_SIGNED: offsets can be negative (function placed before GameDLLInit)\n\tQ_snprintf( sname, MAX_STRING, "ofs:%lld", (long long)((byte*)function - (byte*)svgame.dllFuncs.pfnGameInit ));'),
])
patch(r"engine\platform\win32\lib_win.c", [
  ("GC_SR_FALLBACK",
   '\t// couldn\'t find the function address to return name\n\tCon_Printf( "Can\'t find address: %p\\n", function );\n\n\treturn NULL;',
   '\t// GC_SR_FALLBACK: not exported -> name it by offset from pfnGameInit (handled by COM_FunctionFromName_SR)\n'
   '\t{\n\t\textern const char *COM_OffsetNameForFunction( void *function );\n'
   '\t\tif( function ) return COM_OffsetNameForFunction( function );\n\t}\n\n\treturn NULL;'),
])

# -quietlog: same launch switch as the 32-bit Remake. Filters known chatter and caps repeats of any other line at 3 in everything
# the console prints (log file, console window, in-game console); the UNFILTERED text goes to engine_verbose.log next to the log.
GC_QUIET_C = r'''// GC_QUIETLOG ---------------------------------------------------------------------------------------------
static int s_gc_quiet = -1;
static int s_gc_suppressed;
static FILE *s_gc_verbose;

static qboolean GC_QuietHide( const char *s )
{
	static const char *const prefixes[] = { "TalkMonster:", "Found:", "Firing:", "script \"", "init dead:", "(check for nodegraph",
		"Lightstyle ", "Adding WAD:", "Adding directory:", "FS_AddGameHierarchy", "FS_Rescan", "SV_SetStringArrayMode", "loading ",
		"execing ", "EMPTY AMBIENT", "Squad of", "ucmd->", "CL_SignonReply", NULL };
	static const char *const contains[] = { " has no view_ofs", " has no sequence for act", " won't shoot because", ": picked schedule", NULL };
	static struct { unsigned hash; int count; } seen[512];
	unsigned h = 2166136261u;
	size_t len = 0;
	int i;

	while( s[0] == '^' && s[1] >= '0' && s[1] <= '9' ) s += 2; // colour codes in front of "Error:" / "Warning:"
	for( i = 0; prefixes[i]; i++ )
		if( !strncmp( s, prefixes[i], strlen( prefixes[i] ))) return true;
	for( i = 0; contains[i]; i++ )
		if( strstr( s, contains[i] )) return true;

	// any other line: print the first 3 occurrences (numbers ignored), hide the rest
	for( ; s[len] && s[len] != '\n'; len++ )
	{
		unsigned char c = (unsigned char)s[len];
		if( c >= '0' && c <= '9' ) continue;
		h = ( h ^ c ) * 16777619u;
	}
	if( len < 12 ) return false;
	i = h & 511;
	if( seen[i].hash != h ) { seen[i].hash = h; seen[i].count = 0; }
	return ++seen[i].count > 3;
}

static qboolean GC_QuietFilter( const char *s )
{
	static qboolean line_start = true, hiding;
	size_t n;

	if( s_gc_quiet < 0 ) s_gc_quiet = Sys_CheckParm( "-quietlog" ) ? 1 : 0;
	if( !s_gc_quiet ) return false;

	if( !s_gc_verbose ) s_gc_verbose = fopen( "engine_verbose.log", "w" );
	if( s_gc_verbose ) { fputs( s, s_gc_verbose ); fflush( s_gc_verbose ); }

	if( line_start ) hiding = GC_QuietHide( s );
	n = strlen( s );
	if( n > 0 ) line_start = ( s[n - 1] == '\n' );
	if( hiding ) s_gc_suppressed++;
	return hiding;
}
// ---------------------------------------------------------------------------------------------------------------

void Sys_CloseLog( const char *finalmsg )'''
patch(r"engine\common\sys_con.c", [
  ("GC_QUIETLOG",
   "void Sys_CloseLog( const char *finalmsg )", GC_QUIET_C),
  ("GC_QUIETLOG_HOOK",
   '\tif( debug && !Q_strcmp( buffer, "0\\n" ))\n\t\treturn; // hlrally spam\n',
   '\tif( debug && !Q_strcmp( buffer, "0\\n" ))\n\t\treturn; // hlrally spam\n\n\tif( GC_QuietFilter( buffer ))\n\t\treturn; // GC_QUIETLOG_HOOK\n'),
  ("GC_QUIETLOG_SUMMARY",
   "\tfputc( '\\n', s_ld.logfile );\n\tfputs( \"====",
   "\tif( s_gc_quiet > 0 ) fprintf( s_ld.logfile, \"\\n[quietlog] %d chatter/repeated lines hidden; the unfiltered output is in engine_verbose.log\\n\", s_gc_suppressed ); // GC_QUIETLOG_SUMMARY\n\tfputc( '\\n', s_ld.logfile );\n\tfputs( \"===="),
])
