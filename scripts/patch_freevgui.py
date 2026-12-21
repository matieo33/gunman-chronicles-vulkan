"""Make a patched COPY of the engine's freevgui for in-DLL (static) use. Usage: python -I patch_freevgui.py <freevgui_src> <out_dir>
The engine tree is never modified.

Fix: static-initialisation-order crash. freevgui overrides global operator new/delete and routes them through the function
pointers staticMalloc/staticFree, which are initialised by *dynamic initialisers* (the pointers take the address of an imported
CRT function, so the compiler can't constant-initialise them). Other freevgui globals (staticApp, fontCacheDar, ...) run their
constructors earlier, call operator new, and jump through the still-NULL staticMalloc -> call to address 0 while the DLL loads
(Windows error 1114, "DLL initialization routine failed"). Nothing installs custom allocators in the Xash3D path, so make the
hooks NULL-safe and fall back to the CRT until a hook is installed.
"""
import os, re, shutil, sys
src, dst = sys.argv[1], sys.argv[2]
if os.path.exists(dst): shutil.rmtree(dst)
shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".git", ".gitignore"))
p = os.path.join(dst, "vgui.cpp")
t = open(p, encoding="utf-8", newline="").read()
orig = t
def sub(pattern, repl, count, flags=0):
    global t
    t, n = re.subn(pattern, repl, t, flags=flags)
    assert n == count, "freevgui patch: expected %d match(es) for %r, got %d" % (count, pattern, n)
sub(r"(static void \*\( \*staticMalloc \)\( size_t size \) = )malloc;", r"\1nullptr; /* gc: was malloc (dynamic init, ordering crash) */", 1)
sub(r"(static void \( \*staticFree \)\( void \*block \) = )free;", r"\1nullptr; /* gc: was free */", 1)
sub(r"useInstalledAllocators\(\) \? staticMalloc\( size \) : malloc\( size \)", "( staticMalloc && useInstalledAllocators() ) ? staticMalloc( size ) : malloc( size )", 2)
sub(r"if\( useInstalledAllocators\(\) \)\r?\n(\s*)staticFree\( p \);", r"if( staticFree && useInstalledAllocators() )\n\1staticFree( p );", 2)
assert t != orig
open(p, "w", encoding="utf-8", newline="").write(t)

# --- Fix 2: VGUI images never load (missing outline, TEMP title, ammo icons, ...) -------------------------------------------------
# FileInputStream used plain fopen("gfx/vgui/640_metalhud.tga"). The original vgui.dll read through the engine file system, which
# sees the read-only game folder (-rodir). With fopen only the writable run folder is searched, so every BitmapTGA came up empty.
# Fall back to <rodir>/<game>/<name>, taken from the process command line (-rodir / -game).
p2 = os.path.join(dst, "inputstream.cpp")
t2 = open(p2, encoding="utf-8", newline="").read()
orig2 = t2
helper = r"""
// gc: open through the read-only game folder (-rodir) too -- see scripts\patch_freevgui.py
#include <string.h>
#include <stdlib.h>
#ifdef _WIN32
extern "C" __declspec( dllimport ) char *__stdcall GetCommandLineA( void );
#endif

static const char *gc_cmdArg( const char *key, char *out, size_t outSize )
{
	out[0] = 0;
#ifdef _WIN32
	const char *cmd = GetCommandLineA();
	size_t klen = strlen( key );

	while( cmd && *cmd )
	{
		while( *cmd == ' ' ) cmd++;

		char token[1024];
		size_t n = 0;
		bool quoted = false;

		while( *cmd && ( quoted || *cmd != ' ' ))
		{
			if( *cmd == '"' ) quoted = !quoted;
			else if( n < sizeof( token ) - 1 ) token[n++] = *cmd;
			cmd++;
		}
		token[n] = 0;

		if( n == klen && !_stricmp( token, key ))
		{
			while( *cmd == ' ' ) cmd++;

			n = 0;
			quoted = false;
			while( *cmd && ( quoted || *cmd != ' ' ))
			{
				if( *cmd == '"' ) quoted = !quoted;
				else if( n < outSize - 1 ) out[n++] = *cmd;
				cmd++;
			}
			out[n] = 0;
			return out;
		}
	}
#else
	(void)key; (void)outSize;
#endif
	return out;
}

static FILE *gc_openFile( const char *name, const char *mode )
{
	FILE *f = fopen( name, mode );
	if( f ) return f;

	static char rodir[1024], game[128];
	static bool parsed = false;
	if( !parsed )
	{
		gc_cmdArg( "-rodir", rodir, sizeof( rodir ));
		gc_cmdArg( "-game", game, sizeof( game ));
		parsed = true;
	}

	if( rodir[0] )
	{
		char path[2048];
		if( game[0] )
		{
			snprintf( path, sizeof( path ), "%s/%s/%s", rodir, game, name );
			f = fopen( path, mode );
			if( f ) return f;
		}
		snprintf( path, sizeof( path ), "%s/%s", rodir, name );
		f = fopen( path, mode );
	}
	return f;
}

FileInputStream::FileInputStream("""
t2, n = re.subn(r"FileInputStream::FileInputStream\(", lambda m: helper.lstrip("\n").replace("FileInputStream::FileInputStream(", "FileInputStream::FileInputStream(", 1), t2, count=1)
assert n == 1
t2, n = re.subn(r'fp = fopen\( name, textmode \? "rt" : "rb" \);', 'fp = gc_openFile( name, textmode ? "rt" : "rb" );', t2)
assert n == 1, "inputstream fopen"
# fseek returns 0 on success (they inverted it), and seekRelative/seekEnd had swapped arguments
t2, n = re.subn(r"success = fseek\( fp, 0, SEEK_SET \) != 0;[^\r\n]*", "success = fseek( fp, 0, SEEK_SET ) == 0;", t2); assert n == 1
t2, n = re.subn(r"success = fseek\( fp, SEEK_CUR, count \) != 0;", "success = fseek( fp, count, SEEK_CUR ) == 0;", t2); assert n == 1
t2, n = re.subn(r"success = fseek\( fp, SEEK_END, 0 \) != 0;", "success = fseek( fp, 0, SEEK_END ) == 0;", t2); assert n == 1
assert t2 != orig2
open(p2, "w", encoding="utf-8", newline="").write(t2)
print("freevgui inputstream patched")
print("freevgui patched ->", dst)
