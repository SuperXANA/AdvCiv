"""Check the exact reviewed favorite combat blocks and city cache ownership."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

BASELINE = "5970334b64a875b5cdb370c94fc9a98db4eacda6"
PREVIOUS = "23c04df147b19b98bfa0a71ff1665b5bb39ea8fd"
MARKER = b"// XANA: 06-07-2025 Leader-Specific Favorite Unit Combat Type"
ROOT = Path(__file__).resolve().parents[2]
PATHS = ("CvGameCoreDLL/CvCityAI.cpp", "CvGameCoreDLL/CvPlayerAI.cpp")

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--expect-previous", action="store_true")
args = parser.parse_args()


def git(*arguments):
    return subprocess.check_output(["git", "-C", str(ROOT), *arguments])


def favorite_blocks(raw):
    parts = raw.split(MARKER)
    assert len(parts) == 9
    return parts[1::2]


def block(raw, signature):
    start = raw.index(signature)
    opening = raw.index("{", start)
    depth = 1
    for end in range(opening + 1, len(raw)):
        depth += (raw[end] == "{") - (raw[end] == "}")
        if depth == 0:
            return raw[start:end + 1]
    raise AssertionError(signature)


if not args.expect_previous:
    for path in PATHS:
        previous = git("show", PREVIOUS + ":" + path)
        assert favorite_blocks((ROOT / path).read_bytes()) == favorite_blocks(previous), path
        patch = git("diff", "--unified=0", BASELINE, "--", path)
        hunks = re.split(br"(?m)(?=^@@ )", patch)[1:]
        assert len(hunks) == 4 and all(MARKER in h for h in hunks), path

city_path = PATHS[0]
if args.expect_previous:
    city_raw = git("show", PREVIOUS + ":" + city_path)
else:
    city_raw = (ROOT / city_path).read_bytes()
city = city_raw.decode("latin-1")
ctor = block(city, "CvCityAI::CvCityAI()")
dtor = block(city, "CvCityAI::~CvCityAI()")
allocated = set(re.findall(r"\b(\w+) = new \w+\[", ctor))
deleted = set(re.findall(r"SAFE_DELETE_ARRAY\((\w+)\)", dtor))
assert deleted <= allocated
expected_missing = {"m_aiCachePlayerClosenessTurn", "m_aiCachePlayerClosenessDistance"}
assert allocated - deleted == (expected_missing if args.expect_previous else set())

CPP = r'''
#include <cassert>
#include <cstddef>

enum { MAX_PLAYERS = 18, NUM_YIELD_TYPES = 3, NUM_COMMERCE_TYPES = 4,
       NUM_CITY_PLOTS = 21, CITYSAFETY_SAFE = 0, NO_BUILD = -1 };
typedef int BuildTypes;
static int gDeleteCalls;
static int gCacheDeletes;
static int* gTurn;
static int* gDistance;
#define FAssert(assertion) assert(assertion)
#define FOR_EACH_ENUM(CityPlot) for (int eLoopCityPlot = 0; eLoopCityPlot < NUM_CITY_PLOTS; ++eLoopCityPlot)

template<typename T>
static void deleteArray(T*& ptr)
{
    assert(ptr != NULL);
    void* const address = ptr;
    if (address == gTurn || address == gDistance)
        ++gCacheDeletes;
    delete[] ptr;
    ptr = NULL;
    ++gDeleteCalls;
}
#define SAFE_DELETE_ARRAY(pointer) deleteArray(pointer)

static struct { int getNumEmphasizeInfos() const { return 3; } } GC;

struct CvCityAI {
    bool* m_pbEmphasize;
    int *m_aiEmphasizeYieldCount, *m_aiEmphasizeCommerceCount;
    int *m_aiSpecialYieldMultiplier, *m_aiPlayerCloseness;
    int *m_aiCachePlayerClosenessTurn, *m_aiCachePlayerClosenessDistance;
    int* m_aiBestBuildValue;
    BuildTypes* m_aeBestBuild;
    BuildTypes m_eBestBuild;
    int m_iCultureWeight, m_iEmphasizeAvoidGrowthCount, m_iEmphasizeGreatPeopleCount;
    int m_iWorkersNeeded, m_iWorkersHave, m_iNeededFloatingDefenders;
    int m_iNeededFloatingDefendersCacheTurn, m_iCityValPercent, m_eSafety;
    bool m_bForceEmphasizeCulture, m_bStrongEmphasis, m_bAssignWorkDirty;
    void AI_ClearConstructionValueCache() {}
    CvCityAI();
    ~CvCityAI();
};

@CTOR@
@DTOR@

int main()
{
    for (int cycle = 0; cycle < 100; ++cycle) {
        gDeleteCalls = gCacheDeletes = 0;
        {
            CvCityAI city;
            gTurn = city.m_aiCachePlayerClosenessTurn;
            gDistance = city.m_aiCachePlayerClosenessDistance;
            assert(gTurn != gDistance);
            for (int i = 0; i < MAX_PLAYERS; ++i) {
                assert(gTurn[i] == -1);
                assert(gDistance[i] == -1);
            }
        }
        assert(gDeleteCalls == (@OLD@ ? 7 : 9));
        assert(gCacheDeletes == (@OLD@ ? 0 : 2));
        if (@OLD@) {
            delete[] gTurn;
            delete[] gDistance;
        }
    }
}
'''
source = (CPP.replace("@CTOR@", ctor).replace("@DTOR@", dtor)
          .replace("@OLD@", "true" if args.expect_previous else "false"))
with tempfile.TemporaryDirectory() as temp:
    path = Path(temp) / "check.cpp"
    exe = Path(temp) / "check"
    path.write_text(source)
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++03", "-fno-exceptions",
                    "-Werror", "-Wall", "-Wextra", "-pedantic", "-fno-pie", "-no-pie",
                    "-fsanitize=address,undefined", str(path), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"},
                   check=True)
if args.expect_previous:
    print("Previous-source control: both cache allocations survive each actual extracted destructor.")
else:
    print("All eight marked blocks preserved, no unrelated diffs, and both caches freed in 100 cycles.")
