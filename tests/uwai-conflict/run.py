"""Build the production store against its pinned SQLite sources and run its regressions on Linux."""
from pathlib import Path
import re
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
DLL = HERE.parents[1] / "CvGameCoreDLL"


def main():
    makefile = (DLL / "BuildSQLite" / "Makefile.sqlite").read_text()
    manifest = makefile.split("SQLITE_OBJS =", 1)[1].split("\n\n", 1)[0]
    source_names = re.findall(r"\\(\w+)\.obj\b", manifest)
    assert source_names and len(source_names) == len(set(source_names))
    with tempfile.TemporaryDirectory() as temporary:
        build = Path(temporary)
        sources = [DLL / "sqlite" / (name + ".c") for name in source_names]
        subprocess.run(["cc", "-std=gnu89", "-DSQLITE_CORE", "-DSQLITE_THREADSAFE=1",
                        "-DSQLITE_OMIT_LOAD_EXTENSION", "-c"] + sources, cwd=build, check=True)
        test = build / "history-test"
        # The native DLL uses its Windows PCH. The portable store needs only SQLite and the STL.
        subprocess.run(["c++", "-std=c++03", "-Wall", "-Wextra", "-DCvGameCoreDLL_h", "-I", DLL,
                        HERE / "history.cpp", DLL / "RememberedConflictStore.cpp",
                        *sorted(build.glob("*.o")), "-pthread", "-o", test], check=True)
        subprocess.run([test, build / "history.sqlite"], check=True)


if __name__ == "__main__":
    main()
