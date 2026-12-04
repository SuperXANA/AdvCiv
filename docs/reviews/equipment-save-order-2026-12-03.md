# Equipment save order

Source: Claude co-authored reduced equipment overlay `9bd86bbfd64e3c74ce21dfc3b66fddb486e8beb1`. Original gameplay source `2c5fc754b3d679dd52b6cfa56a6b50e4d3107a60` remains read-only. Reuse of the older EquipmentGates assistant branch would replace its independent review snapshot with the reduced overlay, so the save repair has a separate assistant ref.

The original armory read at CvPlayer.cpp:14458 came between the demographics condition and its barbarian fallback. For flags 12–23 the player reader loaded stored visibility and then the barbarian fallback could overwrite it. The marked armory block now follows the complete demographics conditional, before the next stream fields. Flag 24 still consumes the same two armory fields in the same order. No explicit C++ exception handling was added.

The localized actual reader/writer fixture passed 28 strict C++03, no-exceptions, UBSan cases across flags 11 through 24 and ordinary and barbarian players. The original source fails the flag-12 negative control. The trade rule host fixture also passed. No full DLL or live-game verification is claimed.

Do not restore the earlier gameplay files wholesale. The exact original CvUnit.h at lines 703–716 has a missing declaration terminator and duplicate inline level methods. CvUnit.cpp:10669 calls missing magic-research APIs, and its unit flag 8 writes three additional maps without a distinct new stream layout. At the reduced tip, equipment XML/schema are outside the mounted Assets tree. This repair does not stand in for the missing original acquisition, equipment ownership and prerequisite integration. Resume full validation when those contracts are supplied.
