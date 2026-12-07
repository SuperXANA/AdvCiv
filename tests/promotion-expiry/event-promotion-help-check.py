#!/usr/bin/env python3
"""Exercise the production event promotion tooltip with and without a target."""
from pathlib import Path
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
source = (root / "CvGameCoreDLL/CvGameTextMgr.cpp").read_text()
start = source.index("void CvGameTextMgr::setEventHelp(")
match = re.search(
    r"\tif \([^\n]*NO_PROMOTION != kEvent\.getUnitPromotion\(\)\)\n"
    r"\t\{\n.*?\n\t\}",
    source[start:],
    re.DOTALL,
)
assert match is not None

harness = r"""
#include <cassert>
#include <cstring>
#include <string>

enum PromotionTypes { NO_PROMOTION = -1, PROMOTION_AMBUSH };
struct Event {
    PromotionTypes promotion;
    PromotionTypes getUnitPromotion() const { return promotion; }
};
struct PromotionInfo {
    const wchar_t* getTextKeyWide() const { return L"TXT_KEY_PROMOTION_AMBUSH"; }
};
struct Globals {
    PromotionInfo getInfo(PromotionTypes promotion) const {
        assert(promotion == PROMOTION_AMBUSH);
        return PromotionInfo();
    }
} GC;
struct UnitName {
    const wchar_t* GetCString() const { return L"Scout"; }
};
struct GameInterface {
    const wchar_t* getText(const char* key, const wchar_t* unit,
            const wchar_t* promotion) const {
        assert(std::strcmp(key, "TXT_KEY_EVENT_UNIT_PROMOTION") == 0);
        assert(std::wstring(unit) == L"Scout");
        assert(std::wstring(promotion) == L"TXT_KEY_PROMOTION_AMBUSH");
        return L"Scout gains Ambush";
    }
};
GameInterface gameInterface;
GameInterface* const gDLL = &gameInterface;
const wchar_t* const NEWLINE = L"\n";

std::wstring eventHelp(bool hasUnit, PromotionTypes promotion) {
    Event const kEvent = {promotion};
    UnitName const szUnit;
    UnitName const* const pUnit = hasUnit ? &szUnit : NULL;
    std::wstring szBuffer;
    (void)pUnit;
    EVENT_PROMOTION_HELP
    return szBuffer;
}

int main() {
    assert(eventHelp(false, PROMOTION_AMBUSH).empty());
    assert(eventHelp(true, PROMOTION_AMBUSH) == L"\nScout gains Ambush");
    assert(eventHelp(false, NO_PROMOTION).empty());
    assert(eventHelp(true, NO_PROMOTION).empty());
}
"""

with tempfile.TemporaryDirectory() as directory:
    source_path = Path(directory) / "event_promotion_help.cpp"
    executable = Path(directory) / "event_promotion_help"
    source_path.write_text(harness.replace("EVENT_PROMOTION_HELP", match.group()))
    subprocess.run(
        ["g++", "-std=c++03", "-fno-exceptions", "-Wall", "-Wextra", "-Werror",
         "-pedantic", str(source_path), "-o", str(executable)],
        check=True,
    )
    subprocess.run([str(executable)], check=True, cwd=directory)

print("Event promotion help passed all four target and promotion combinations")
