/* dllprobe: load a DLL outside the engine and report WHY it fails (error code + first-chance exceptions with a stack of module+RVA).
   Built by the CMake target "dllprobe".   Use: dllprobe.exe <path-to-dll> [required export...] */
#include <windows.h>
#include <stdio.h>
#include <string.h>

static const char *base(const char *p){ const char *s = strrchr(p,'\\'); return s ? s+1 : p; }

static void describe(void *addr, char *out, size_t n)
{
	HMODULE m = NULL; char path[MAX_PATH] = "?";
	if (GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, (LPCSTR)addr, &m) && m)
	{
		GetModuleFileNameA(m, path, MAX_PATH);
		_snprintf(out, n, "%s+0x%llX", base(path), (unsigned long long)((char*)addr - (char*)m));
	}
	else _snprintf(out, n, "%p", addr);
}

static LONG CALLBACK veh(PEXCEPTION_POINTERS ep)
{
	DWORD c = ep->ExceptionRecord->ExceptionCode;
	void *frames[32]; USHORT nf; char d[MAX_PATH + 40]; int i;
	if (c == 0x406D1388 || c == 0x40010006 || c == 0x4001000A) return EXCEPTION_CONTINUE_SEARCH; /* thread name / debug print */
	describe(ep->ExceptionRecord->ExceptionAddress, d, sizeof d);
	printf("\n*** EXCEPTION 0x%08lX at %s\n", c, d);
	if (c == 0xC0000005 && ep->ExceptionRecord->NumberParameters >= 2)
		printf("    access violation: %s address 0x%llX\n", ep->ExceptionRecord->ExceptionInformation[0] == 0 ? "READ" : ep->ExceptionRecord->ExceptionInformation[0] == 1 ? "WRITE" : "DEP/EXEC",
			(unsigned long long)ep->ExceptionRecord->ExceptionInformation[1]);
	if (c == 0xE06D7363) printf("    (C++ exception thrown)\n");
	nf = CaptureStackBackTrace(0, 32, frames, NULL);
	for (i = 0; i < nf; i++) { describe(frames[i], d, sizeof d); printf("    #%02d %s\n", i, d); }
	/* The unwinder can't walk past a call through NULL, so scan the raw stack at the fault for return addresses into loaded modules. */
	{
		void **sp = (void**)ep->ContextRecord->Rsp; int shown = 0;
		printf("    RIP=%p RSP=%p RAX=%p RCX=%p RDX=%p\n", (void*)ep->ContextRecord->Rip, (void*)sp, (void*)ep->ContextRecord->Rax, (void*)ep->ContextRecord->Rcx, (void*)ep->ContextRecord->Rdx);
		printf("    stack scan (return-address candidates, nearest first):\n");
		for (i = 0; i < 160 && shown < 14; i++)
		{
			HMODULE m = NULL; void *v = sp[i];
			if (v && GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, (LPCSTR)v, &m) && m && v != (void*)m)
			{
				describe(v, d, sizeof d);
				printf("      [rsp+0x%03X] %s\n", i * 8, d);
				shown++;
			}
		}
	}
	fflush(stdout);
	return EXCEPTION_CONTINUE_SEARCH;
}

int main(int argc, char **argv)
{
	HMODULE h; char dir[MAX_PATH], *sl; int i, missing = 0;
	if (argc < 2) { printf("usage: dllprobe <dll> [required export...]\n"); return 2; }
	setvbuf(stdout, NULL, _IONBF, 0);
	AddVectoredExceptionHandler(1, veh);
	strncpy(dir, argv[1], MAX_PATH - 1); dir[MAX_PATH - 1] = 0;
	sl = strrchr(dir, '\\'); if (sl) { *sl = 0; SetDllDirectoryA(dir); }
	printf("Loading %s\n", argv[1]);
	h = LoadLibraryExA(argv[1], NULL, LOAD_WITH_ALTERED_SEARCH_PATH);
	if (!h)
	{
		DWORD e = GetLastError(); char msg[512] = "";
		FormatMessageA(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, NULL, e, 0, msg, sizeof msg, NULL);
		printf("\nLoadLibrary FAILED, GetLastError = %lu : %s\n", e, msg);
		return 1;
	}
	printf("\nLoadLibrary OK (module %p). The DLL initialises fine outside the engine.\n", (void*)h);
	for (i = 2; i < argc; i++)
	{
		void *p = (void*)GetProcAddress(h, argv[i]);
		printf("export %-24s %s\n", argv[i], p ? "ok" : "MISSING");
		if (!p) missing = 1;
	}
	return missing;
}
