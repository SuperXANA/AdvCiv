"""Compile the exact hated-civic scoring block with a narrow C++03 fixture."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
PRIOR = "093dda6952544849e314dc25bcef9c923b75e946"
PATH = "CvGameCoreDLL/CvPlayerAI.cpp"
PARSER = argparse.ArgumentParser(description=__doc__)
PARSER.add_argument("--expect-original", action="store_true")
ARGS = PARSER.parse_args()
if ARGS.expect_original:
    source = subprocess.check_output(
        ["git", "-C", str(ROOT), "show", PRIOR + ":" + PATH]
    ).decode("latin-1")
else:
    source = (ROOT / PATH).read_text(encoding="latin-1")

fn_start = source.index("int CvPlayerAI::AI_civicValue(")
start = source.index("if (getHateCivic() == eCivic &&", fn_start)
end = source.index("\n\t}", source.index("{", start)) + len("\n\t}")
assert end < source.index("return iValue;", start) and start < source.index("int CvPlayerAI::AI_GPModifierCivicVal", fn_start)

cpp = r'''
#include <cassert>
#include <climits>
#include <iostream>

typedef long __int64;
typedef char host_long_must_be_64_bit[(sizeof(__int64) == 8) ? 1 : -1];

enum CivicTypes { NO_CIVIC = -1, CIVIC_HATED, CIVIC_OTHER };
struct CvPlayerAI {
    CivicTypes eHateCivic;
    CivicTypes getHateCivic() const { return eHateCivic; }
    int score(CivicTypes eCivic, int iValue) const {
        @BLOCK@
        return iValue;
    }
};

int main()
{
    CvPlayerAI ai = { CIVIC_HATED };
    int differences = 0, expectedDifferences = 0, cases = 0;
    const int boundaries[] = {INT_MIN, -1, 0, 1, 2, 99, 100, 166, 167, 168,
                              333, 334, INT_MAX - 1, INT_MAX};
    for (int iPass = 0; iPass < 2; ++iPass)
    {
        int const iCount = (iPass == 0 ? 8193 : sizeof(boundaries) / sizeof(boundaries[0]));
        for (int i = 0; i < iCount; ++i)
        {
            int const iInput = (iPass == 0 ? i : boundaries[i]);
            int const iExpected = (iInput <= 0 ? iInput :
                iInput / 167 * 100 + (iInput % 167) * 100 / 167);
            int const iActual = ai.score(CIVIC_HATED, iInput);
            if (iActual != iExpected)
                ++differences;
            if (ORIGINAL && iInput > 0 && iInput % 167 > 1)
                ++expectedDifferences;
            if (ORIGINAL && iInput > 0)
                assert(iActual == iInput / 167 * 100);
            else
                assert(iActual == iExpected);
            assert(ai.score(CIVIC_OTHER, iInput) == iInput);
            CvPlayerAI aiNoHate = { NO_CIVIC };
            assert(aiNoHate.score(CIVIC_HATED, iInput) == iInput);
            cases += 3;
        }
    }
    assert(ai.score(CIVIC_HATED, 166) == (ORIGINAL ? 0 : 99));
    assert(ai.score(CIVIC_HATED, 167) == 100);
    assert(differences == expectedDifferences);
    std::cout << cases << " exact-source scoring checks, " << differences
              << " differences from the intended 100/167 ratio.\n";
}
'''
cpp = cpp.replace("@BLOCK@", source[start:end]).replace("ORIGINAL", "true" if ARGS.expect_original else "false")
with tempfile.TemporaryDirectory() as tmp:
    inp = Path(tmp) / "civic.cpp"
    exe = Path(tmp) / "civic-test"
    inp.write_text(cpp)
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++03", "-fno-exceptions", "-Wall", "-Wextra",
                    "-Werror", "-pedantic", "-fno-pie", "-no-pie", "-fsanitize=address,undefined",
                    str(inp), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True,
                   env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})
