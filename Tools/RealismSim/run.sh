#!/bin/bash
# Checks the Realism System code without the MSVC toolchain (needs g++ and python3).
#  1. stub/: syntax check and unit test of CvAIVectorMemory.cpp
#  2. mock/: extracts the realism code from CvPlayerAI.cpp/.h and CvEnums.h, compiles it
#     against a tiny fake game world and plays through diplomatic stories (all modes).
# Exit code 0 means that every check passed.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$HERE/../../CvGameCoreDLL"
FLAGS="-std=c++98 -Wall -Wextra -Wno-unused-parameter"
python3 "$HERE/mock/extract.py"
cp "$HERE/mock/RealismEnums.gen.h" "$HERE/stub/"
g++ $FLAGS -fsyntax-only -I"$HERE/stub" -I"$SRC" "$SRC/CvAIVectorMemory.cpp"
echo "SYNTAX OK: CvAIVectorMemory.cpp"
g++ $FLAGS -I"$HERE/stub" -I"$SRC" "$HERE/stub/test_memory.cpp" "$SRC/CvAIVectorMemory.cpp" -o "$HERE/stub/test_memory"
"$HERE/stub/test_memory"
g++ $FLAGS -I"$HERE/mock" -I"$SRC" "$HERE/mock/sim.cpp" "$SRC/CvAIVectorMemory.cpp" -o "$HERE/mock/sim"
"$HERE/mock/sim"
"$HERE/mock/sim" 0 | tail -1
"$HERE/mock/sim" 1 | tail -1
