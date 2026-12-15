/* XANA: 2026-12-15 VC 7.1 and the Civ4 Platform SDK (ChatGPT).
   Forced into os_win.c only. Keep the Windows VFS syscall name, index,
   64-bit return value and Win32 calling convention intact. */
#ifndef CIV4_SQLITE_VC71_TICKS_H
#define CIV4_SQLITE_VC71_TICKS_H
#if defined(_WIN32) && defined(_MSC_VER) && _MSC_VER == 1310
# include "sqliteInt.h"
# include "os_win.h"

typedef ULONGLONG (WINAPI *Civ4TickCount64Proc)(VOID);

static ULONGLONG WINAPI civ4SqliteTickCount64(VOID)
{
    HMODULE kernel = GetModuleHandleW(L"kernel32.dll");
    if (kernel != NULL) {
        Civ4TickCount64Proc proc = (Civ4TickCount64Proc)
            GetProcAddress(kernel, "GetTickCount64");
        if (proc != NULL) return proc();
    }
    /* SQLite 3.55.0 only mixes this into winRandomness. The 32-bit
       fallback wraps, so do not reuse it for elapsed-time calculations. */
    return (ULONGLONG)GetTickCount();
}

/* os_win.c takes the address in a table, so use an object-like macro. */
# define GetTickCount64 civ4SqliteTickCount64
#endif
#endif
/* XANA: END VC 7.1 tick lookup. */
