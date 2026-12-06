"""Exercise the actual CvPlayerAI version flag and counter-array stream slices."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
PATH = "CvGameCoreDLL/CvPlayerAI.cpp"
BASELINE = "5970334b64a875b5cdb370c94fc9a98db4eacda6"
PREVIOUS = "20e5099de2e94774e238fc9d33aded7732fd7e05"

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--expect-original", action="store_true")
args = parser.parse_args()


def at_commit(ref):
    return subprocess.check_output(["git", "-C", str(ROOT), "show", f"{ref}:{PATH}"]).decode("latin-1")


def stream_slices(source, kind):
    signature = f"void CvPlayerAI::{kind}(FDataStreamBase* pStream)"
    method = source[source.index(signature):]
    op = "Read" if kind == "read" else "Write"
    header_end = f"pStream->{op}({'&' if kind == 'read' else ''}uiFlag);"
    flag = method[method.index("uint uiFlag"):method.index(header_end) + len(header_end)]
    start = method.index(f"pStream->{op}(MAX_PLAYERS, m_aiSameReligionCounter);")
    body = method[start:method.index("// <advc.079>", start)]
    return flag + "\n" + body


source = at_commit(PREVIOUS) if args.expect_original else (ROOT / PATH).read_bytes().decode("latin-1")
baseline = at_commit(BASELINE)

CPP = r'''
#include <algorithm>
#include <cassert>
#include <cstddef>
#include <iostream>
#include <vector>

typedef unsigned int uint;
enum { MAX_PLAYERS = 18, SUFFIX = 18765432 };

// The stream substitutes a word cursor for the executable's int[] serialization.
struct FDataStreamBase {
    std::vector<int> data;
    std::size_t cursor;
    FDataStreamBase() : cursor(0) {}

    void Write(int value) { data.push_back(value); }
    void Write(uint value) { Write(static_cast<int>(value)); }
    void Write(int count, const int* values) {
        for (int i = 0; i < count; ++i) Write(values[i]);
    }
    void Read(int* value) {
        assert(cursor < data.size());
        *value = data[cursor++];
    }
    void Read(uint* value) { int n = 0; Read(&n); *value = static_cast<uint>(n); }
    void Read(int count, int* values) {
        for (int i = 0; i < count; ++i) Read(&values[i]);
    }
};

struct SavedExpansionistHate {
    int value;
    SavedExpansionistHate() : value(-9) {}
    void read(FDataStreamBase* pStream) { pStream->Read(&value); }
    void write(FDataStreamBase* pStream) const { pStream->Write(value); }
};

class CvPlayerAI {
public:
    int m_aiSameReligionCounter[MAX_PLAYERS], m_aiDifferentReligionCounter[MAX_PLAYERS];
    int m_aiFavoriteCivicCounter[MAX_PLAYERS], m_aiBonusTradeCounter[MAX_PLAYERS];
    int m_aiShareRelativeProgressCounter[MAX_PLAYERS];
    int m_aiPeacetimeTradeValue[MAX_PLAYERS], m_aiPeacetimeGrantValue[MAX_PLAYERS];
    int m_aiGoldTradedTo[MAX_PLAYERS], m_aiAttitudeExtra[MAX_PLAYERS];
    SavedExpansionistHate m_arExpansionistHate;

    void read(FDataStreamBase* pStream) { @FEATURE_READ@ }
    void write(FDataStreamBase* pStream) const { @FEATURE_WRITE@ }
    void writeBaseline(FDataStreamBase* pStream) const { @BASE_WRITE@ }
};

int main() {
    int cases = 0;
    for (int seed = 0; seed < 64; ++seed) {
        CvPlayerAI original;
        original.m_arExpansionistHate.value = 900000 + seed;
        for (int i = 0; i < MAX_PLAYERS; ++i) {
            const int offset = seed * 100 + i;
            original.m_aiSameReligionCounter[i] = 10000 + offset;
            original.m_aiDifferentReligionCounter[i] = 20000 + offset;
            original.m_aiFavoriteCivicCounter[i] = 30000 + offset;
            original.m_aiBonusTradeCounter[i] = 40000 + offset;
            original.m_aiShareRelativeProgressCounter[i] = (i % 2 == 0 ? 0 : 50000 + offset);
            original.m_aiPeacetimeTradeValue[i] = 60000 + offset;
            original.m_aiPeacetimeGrantValue[i] = 70000 + offset;
            original.m_aiGoldTradedTo[i] = 80000 + offset;
            original.m_aiAttitudeExtra[i] = -90000 + offset;
        }

        for (int mode = 0; mode < 3; ++mode) {
            FDataStreamBase stream;
            if (mode == 2) {
                original.write(&stream);
                assert(stream.data[0] == (@ORIGINAL@ ? 22 : 23));
            }
            else {
                original.writeBaseline(&stream);
                assert(stream.data[0] == 22);
                if (mode == 0) { // Model the historical slice without the v22 cache.
                    stream.data[0] = 21;
                    stream.data.pop_back();
                }
            }
            const std::size_t endOfRecord = stream.data.size();
            stream.Write(SUFFIX);
            // Keep the old erroneous read bounded for comparison, not a claim
            // that a real checker supplies such data after a player record.
            for (int i = 0; i < MAX_PLAYERS; ++i) stream.Write(-2);

            CvPlayerAI restored;
            std::fill(restored.m_aiShareRelativeProgressCounter,
                    restored.m_aiShareRelativeProgressCounter + MAX_PLAYERS, 42);
            restored.read(&stream);
            if (@ORIGINAL@ && mode != 2) {
                assert(restored.m_aiShareRelativeProgressCounter[0] == original.m_aiPeacetimeTradeValue[0]);
                assert(restored.m_aiPeacetimeTradeValue[0] == original.m_aiPeacetimeGrantValue[0]);
                assert(stream.cursor == endOfRecord + MAX_PLAYERS);
            }
            else {
                for (int i = 0; i < MAX_PLAYERS; ++i) {
                    assert(restored.m_aiSameReligionCounter[i] == original.m_aiSameReligionCounter[i]);
                    assert(restored.m_aiDifferentReligionCounter[i] == original.m_aiDifferentReligionCounter[i]);
                    assert(restored.m_aiFavoriteCivicCounter[i] == original.m_aiFavoriteCivicCounter[i]);
                    assert(restored.m_aiBonusTradeCounter[i] == original.m_aiBonusTradeCounter[i]);
                    assert(restored.m_aiShareRelativeProgressCounter[i] ==
                            (mode == 2 ? original.m_aiShareRelativeProgressCounter[i] : 0));
                    assert(restored.m_aiPeacetimeTradeValue[i] == original.m_aiPeacetimeTradeValue[i]);
                    assert(restored.m_aiPeacetimeGrantValue[i] == original.m_aiPeacetimeGrantValue[i]);
                    assert(restored.m_aiGoldTradedTo[i] == original.m_aiGoldTradedTo[i]);
                    assert(restored.m_aiAttitudeExtra[i] == original.m_aiAttitudeExtra[i]);
                }
                assert(restored.m_arExpansionistHate.value ==
                        (mode == 0 ? -9 : original.m_arExpansionistHate.value));
                assert(stream.cursor == endOfRecord);
                int suffix = 0;
                stream.Read(&suffix);
                assert(suffix == SUFFIX);
            }
            ++cases;
        }
    }
    std::cout << cases << (@ORIGINAL@ ?
            " cases expose legacy shifts while old feature slices round-trip.\n" :
            " v21/v22 alignment and v23 counter round-trip cases passed.\n");
}
'''

code = (CPP.replace("@FEATURE_READ@", stream_slices(source, "read"))
        .replace("@FEATURE_WRITE@", stream_slices(source, "write"))
        .replace("@BASE_WRITE@", stream_slices(baseline, "write"))
        .replace("@ORIGINAL@", "true" if args.expect_original else "false"))

with tempfile.TemporaryDirectory() as tmp:
    target = Path(tmp) / "rank-save.cpp"
    executable = Path(tmp) / "rank-save"
    target.write_text(code)
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++03", "-fno-exceptions",
                    "-Wall", "-Wextra", "-Werror", "-pedantic", "-fno-pie", "-no-pie",
                    "-fsanitize=address,undefined", str(target), "-o", str(executable)], check=True)
    subprocess.run([str(executable)], env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0",
                                          "UBSAN_OPTIONS": "halt_on_error=1"}, check=True)
