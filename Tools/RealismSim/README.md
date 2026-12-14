# Realism System test tools

Run `./run.sh` (needs g++ and python3). No MSVC or Civ4 SDK required.

- `stub/` - minimal stand-in for the precompiled header; syntax check and
  unit test (`test_memory.cpp`) of `CvAIVectorMemory.cpp`: record, recall by
  similarity, attention weights, forgetting, save/load.
- `mock/` - a tiny fake game world (`CvGameCoreDLL.h`). `extract.py` pulls the
  realism code out of the real `CvPlayerAI.cpp`, `CvPlayerAI.h` and `CvEnums.h`
  (found through the `// XANA: 05-02-2026 Realism System` tags), and `sim.cpp`
  plays it through diplomatic stories and prints how the long-term bond and
  trust develop, which deed is given as the reason, and which attitude the
  leader acts upon. `sim 0` / `sim 1` test the modes.

Limits: the `scaled` class here only mirrors the parts of ScaledNum that the
code uses, and the mock leaders use made-up BtS-like numbers. Passing means the
logic is consistent and C++98-clean, not that the DLL builds. When the realism
code starts using a new game function, add it to `mock/CvGameCoreDLL.h`.
