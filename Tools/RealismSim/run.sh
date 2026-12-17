#!/bin/bash
# Checks the Realism System code without the MSVC toolchain (needs g++ and python3).
#  1. stub/: syntax check and unit test of CvAIVectorMemory.cpp
#  2. mock/: extracts the realism code from CvPlayerAI.cpp/.h and CvEnums.h, compiles it
#     against a tiny fake game world and plays through diplomatic stories (all modes).
#  3. mock/offers: exercises one-sided offers, including UWAI, in all three modes.
# Exit code 0 means that every check passed.
set -eo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$HERE/../../CvGameCoreDLL"
FLAGS="-std=c++98 -Wall -Wextra -Wno-unused-parameter"
python3 "$HERE/mock/extract.py"
# Compile a copy: next to the real CvGameCoreDLL.h, the #include in the
# original would pick up the real precompiled header instead of the stand-in.
cp "$SRC/CvAIVectorMemory.cpp" "$HERE/stub/CvAIVectorMemory.gen.cpp"
cp "$SRC/CvAIVectorMemory.cpp" "$HERE/mock/CvAIVectorMemory.gen.cpp"
cp "$HERE/mock/RealismEnums.gen.h" "$HERE/mock/MemoryEnum.gen.h" "$HERE/stub/"
g++ $FLAGS -fsyntax-only -I"$HERE/stub" -I"$SRC" "$HERE/stub/CvAIVectorMemory.gen.cpp"
echo "SYNTAX OK: CvAIVectorMemory.cpp"
g++ $FLAGS -I"$HERE/stub" -I"$SRC" "$HERE/stub/test_memory.cpp" "$HERE/stub/CvAIVectorMemory.gen.cpp" -o "$HERE/stub/test_memory"
"$HERE/stub/test_memory"
g++ $FLAGS -I"$HERE/mock" -I"$SRC" "$HERE/mock/sim.cpp" "$HERE/mock/CvAIVectorMemory.gen.cpp" -o "$HERE/mock/sim"
"$HERE/mock/sim"
"$HERE/mock/sim" 0 | tail -1
"$HERE/mock/sim" 1 | tail -1
python3 "$HERE/mock/check_timing.py"

# A separate process per mode keeps the production static mode cache intact.
g++ $FLAGS -I"$HERE/mock" -I"$SRC" "$HERE/mock/offers.cpp" -o "$HERE/mock/offers"
for mode in 0 1 2; do
    "$HERE/mock/offers" "$mode"
done
python3 "$HERE/mock/check_diplomacy.py"
