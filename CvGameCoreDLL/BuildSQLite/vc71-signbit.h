/* XANA: 2026-12-15 VC 7.1 C runtime, SQLite sources only (ChatGPT).
   Forced into func.c and vdbemem.c. A test against zero loses -0.0. */
#ifndef CIV4_SQLITE_VC71_SIGNBIT_H
#define CIV4_SQLITE_VC71_SIGNBIT_H
#if defined(_MSC_VER) && _MSC_VER < 1800
# include <float.h>
# include <math.h>
# ifndef signbit
#  define signbit(value) (_copysign(1.0, (double)(value)) < 0.0)
# endif
#endif
#endif
/* XANA: END VC 7.1 signbit. */
