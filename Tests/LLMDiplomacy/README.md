# LLM diplomacy local regression checks

Run from the repository root on Linux with GCC, pthreads and Python 3.8–3.12:

```sh
python3 Tests/LLMDiplomacy/run_tests.py --sanitize
```

The runner copies the current manager and lock sources and extracts the actual
XANA diplomacy blocks from `CvStructs.h/.cpp` into a temporary build directory.
The tests do not duplicate the implementation. Generated sources and binaries
are removed afterward. `CXX` can select a compatible compiler; omit `--sanitize`
when AddressSanitizer/UndefinedBehaviorSanitizer are unavailable.

The Win32 lock shim uses recursive pthread mutexes. Instrumented game stubs
reject game API and RNG access from the worker, and a replacement `operator new`
counts worker allocations. Coverage includes value ownership during vector
relocation, filter dimensions/bounds, selected-only expiration, stale sessions,
bounded mailbox and request storage, duplicates, cancellation and main-thread
imports. Python checks parse the Python 2 source using `lib2to3` and exercise its
actual display method against API stubs. The runner also checks endpoint naming
and private address boundaries, OpenAI request JSON encoding, and bounded
response decoding as C++03. The prompt voice fixture compiles the production
sample builder with XML-shaped rows and a stand-in localizer, including all
four filter dimensions, sample priority, UTF-8, and request size limits.

These are standalone behavioral checks. They do not establish MSVC 7.1 ABI,
engine allocator compatibility, in-game behavior or multiplayer lockstep. ASan
and UBSan do not establish race freedom. LeakSanitizer is disabled because it
cannot run under the host's ptrace instrumentation.

## WinINet loopback smoke test

In a Windows Developer Command Prompt with Python 3.8+ and `cl` on `PATH`, run:

```bat
python Tests\LLMDiplomacy\run_wininet_test.py
```

The fixture builds the actual WinINet transport and JSON codec as a standalone
client, then uses an ephemeral port on `127.0.0.1` for a mock service. It checks
the request path, model and prompt, IPv4 and `localhost`, Unicode responses, no
local bearer credentials, and failure on redirects, HTTP errors and unusable
responses. No configured LLM, provider key or game installation is needed.

With MinGW and Wine, use `--compiler x86_64-w64-mingw32-g++ --launcher wine`
to build and run the same fixture. `--exe` can reuse a standalone test binary
instead. If the test environment maps `advc-llm-loopback.test` to `127.0.0.1`,
add `--hosts-file-alias` to test that hostname and its HTTP Host header as well.
This fixture does not exercise the in-game producer or replace the game DLL's
MSVC 7.1 build checks.
