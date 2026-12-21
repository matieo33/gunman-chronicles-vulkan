// Client-side definition of gc_MakeString (see docs/porting/64BIT_PORTING.md).
// The client DLL compiles a few shared weapon sources from dlls\ for client-side prediction; they reference MAKE_STRING
// but the client never resolves string_t offsets (no server string pool here), so any stable 32-bit value is fine.
// The server DLL has the real implementation (pointer-difference fast path + ALLOC_STRING fallback) in dlls\util.cpp.
int gc_MakeString(const char *s)
{
	static const char base[1] = { 0 };
	return (int)(long long)(s - base);
}
