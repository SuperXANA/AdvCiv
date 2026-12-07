"""Exercise the actual City Bonus tooltip block with engine text stand-ins."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "CvGameCoreDLL/CvGameTextMgr.cpp"
MARK = "// XANA: 05-11-2025 City Bonus Diplomacy Modifier"


def snippets(path):
    source = path.read_text()
    pos = source.index("void CvGameTextMgr::getAttitudeString(")
    start = source.index(MARK, pos) + len(MARK)
    end = source.index(MARK, start)
    formatter = source[source.index(MARK) + len(MARK):source.index(MARK, source.index(MARK) + len(MARK))]
    obscurity = re.search(r"bool bObscurePersonality\s*=.+?;", source[pos:start], re.S)
    passes = re.search(r"for \(int iPass\s*=.+?\)\s*\{", source[pos:start], re.S)
    assert obscurity and passes
    total_type = re.search(r"(\w+) iTotal = 0;", source[pos:start]).group(1)
    return formatter, obscurity[0], passes[0], source[start:end], total_type


FIXTURE = r'''
#include <cassert>
#include <cstdlib>
#include <iostream>
#include <stdint.h>
#define __int64 int64_t
#include <string>
#include <vector>

#define SETCOLR L""
#define ENDCOLR L""
#define TEXT_COLOR(c) L"color"
#define NEWLINE L"\n"
typedef wchar_t wchar;
enum BonusTypes { B0, B1, B2, B3, END_BONUS };
enum PlayerTypes { TARGET };
enum { GAMEOPTION_RANDOM_PERSONALITIES };
#define FOR_EACH_ENUM(name) \
    for (BonusTypes eLoopBonus = B0; eLoopBonus < END_BONUS; \
         eLoopBonus = static_cast<BonusTypes>(eLoopBonus + 1))

int descriptionCalls = 0;
int queryCalls = 0;
struct BonusInfo {
    const wchar* name;
    const wchar* getDescription() const { ++descriptionCalls; return name; }
};
struct Globals {
    const BonusInfo& getInfo(BonusTypes bonus) const {
        static BonusInfo const infos[] = {{L"Maïs"}, {L"Épices"}, {L"Horses"}, {L"Iron"}};
        return infos[bonus];
    }
} GC;

struct Game {
    bool random, debug;
    Game(bool random, bool debug) : random(random), debug(debug) {}
    bool isOption(int option) const { assert(option == GAMEOPTION_RANDOM_PERSONALITIES); return random; }
    bool isDebugMode() const { return debug; }
};
struct PlayerAI {
    int modifiers[END_BONUS];
    explicit PlayerAI(bool configured) {
        modifiers[B0] = configured ? 4 : 0;
        modifiers[B1] = configured ? -3 : 0;
        modifiers[B2] = modifiers[B3] = 0;
    }
    int AI_getBonusPreferenceAttitude(PlayerTypes target, BonusTypes bonus) const {
        assert(target == TARGET); ++queryCalls; return modifiers[bonus];
    }
};
struct CvWString {
    std::wstring value;
    const wchar* GetCString() const { return value.c_str(); }
    void Format(const wchar*, const wchar*, const wchar* name) { value = name; }
};
struct CvWStringBuffer {
    std::wstring value;
    void append(const wchar* s) { value += s; }
    void append(const CvWString& s) { value += s.value; }
};
struct DLL {
    std::vector<std::string> keys;
    std::vector<int> amounts;
    CvWString getText(const char* key, int amount, const wchar* resource) {
        keys.push_back(key); amounts.push_back(amount);
        CvWString result; result.value = resource; return result;
    }
} dll, *gDLL = &dll;

struct CvGameTextMgr {
    void appendToAttitudeBreakdownWithExtraDescription(CvWStringBuffer&, int, int, @TOTAL_TYPE@&,
            char const*, char const*, wchar const*);
    int render(const Game& kGame, const PlayerAI& kPlayer, CvWStringBuffer& szBreakdown);
};
@FORMATTER@
int CvGameTextMgr::render(const Game& kGame, const PlayerAI& kPlayer, CvWStringBuffer& szBreakdown)
{
    PlayerTypes const eTargetPlayer = TARGET;
    @TOTAL_TYPE@ iTotal = 0;
    @OBSCURITY@
    // The old City Bonus block ignored this value. Unrelated lines of the complete
    // getAttitudeString do use it, so preserve compilation of that negative control.
    (void)bObscurePersonality;
    @PASS_LOOP@
    @CITY_BONUS@
    }
    return iTotal;
}

int main()
{
    int failures = 0;
    for (int configured = 0; configured <= 1; ++configured)
    for (int random = 0; random <= 1; ++random)
    for (int debug = 0; debug <= 1; ++debug)
    {
        descriptionCalls = queryCalls = 0;
        dll.keys.clear(); dll.amounts.clear();
        CvGameTextMgr mgr; CvWStringBuffer buffer;
        int const total = mgr.render(Game(random != 0, debug != 0), PlayerAI(configured != 0), buffer);
        bool const hidden = random && !debug;
        bool const visible = configured && !hidden;
        if (descriptionCalls != (visible ? 2 : 0))
        {
            std::cerr << "Eager bonus description lookup: " << descriptionCalls
                      << " in case " << configured << random << debug << '\n';
            failures |= 1;
        }
        if (hidden && queryCalls != 0)
        {
            std::cerr << "Inspected hidden bonus preferences: " << queryCalls << '\n';
            failures |= 1;
        }
        if (hidden && (!buffer.value.empty() || total != 0 || !dll.keys.empty()))
        {
            std::cerr << "Random personalities show named bonus rows: "
                      << dll.keys.size() << ", subtotal " << total << '\n';
            failures |= 2;
        }
        if (!hidden && visible)
        {
            assert(buffer.value == L"\nMaïs\nÉpices" && total == 1);
            assert(dll.keys.size() == 2 && dll.amounts.size() == 2);
            assert(dll.keys[0] == "TXT_KEY_MISC_ATTITUDE_FAVORED_BONUS" && dll.amounts[0] == 4);
            assert(dll.keys[1] == "TXT_KEY_MISC_ATTITUDE_DISFAVORED_BONUS" && dll.amounts[1] == -3);
        }
        else if (!hidden)
            assert(buffer.value.empty() && total == 0 && dll.keys.empty());
    }
    return failures;
}
'''


def check(path, sanitize, old=False):
    text = FIXTURE
    for placeholder, fragment in zip(("FORMATTER", "OBSCURITY", "PASS_LOOP", "CITY_BONUS", "TOTAL_TYPE"), snippets(path)):
        text = text.replace("@" + placeholder + "@", fragment)
    with tempfile.TemporaryDirectory() as temp_dir:
        source = Path(temp_dir) / "tooltip.cpp"
        binary = Path(temp_dir) / "tooltip"
        source.write_text(text, encoding="utf-8")
        flags = ["-std=c++03", "-fno-exceptions", "-Wall", "-Wextra", "-Werror", "-pedantic"]
        if sanitize:
            flags += ["-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-no-pie"]
        subprocess.run(["g++", *flags, str(source), "-o", str(binary)], check=True)
        env = dict(os.environ, ASAN_OPTIONS="detect_leaks=0:halt_on_error=1", UBSAN_OPTIONS="halt_on_error=1")
        proc = subprocess.run([str(binary)], env=env, capture_output=True, text=True)
        if old:
            assert proc.returncode == 3, proc.stderr
            assert "Eager bonus description lookup: 8 in case 000" in proc.stderr
            assert "Random personalities show named bonus rows: 2, subtotal 1" in proc.stderr
        else:
            assert proc.returncode == 0, proc.stderr


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--negative-control", type=Path, help="unmodified CvGameTextMgr.cpp")
    parser.add_argument("--sanitize", action="store_true", help="enable ASan/UBSan for the C++ fixture")
    args = parser.parse_args()
    check(SOURCE, args.sanitize)
    print("Eight actual-source tooltip cases passed (random personalities, Debug, and configured/unconfigured)")
    if args.negative_control:
        check(args.negative_control, args.sanitize, old=True)
        print("Old code reproduces exact random-personality preference disclosure and eight eager description lookups")
