#!/usr/bin/env python3
# XANA: 12-08-2026 Check upgrade tooltip totals above the per-unit price range (ChatGPT)
"""Run both production upgrade tooltip paths with bounded unit quotes."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
PREVIOUS = "fdbaef985a180e95d2fc501eed8a230860e8a38c"


def read(name, previous):
    path = "CvGameCoreDLL/" + name
    if previous:
        return subprocess.check_output(["git", "-C", str(ROOT), "show", PREVIOUS + ":" + path]).decode("latin-1")
    return (ROOT / path).read_text(encoding="latin-1")


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--expect-original", action="store_true")
args = parser.parse_args()
player_src = read("CvPlayer.cpp", args.expect_original)
start = player_src.rindex("\n", 0, player_src.index("CvPlayer::upgradeAllPrice(")) + 1
player = player_src[start:player_src.index("\n}", start) + 2]
header = read("CvPlayer.h", args.expect_original)
declaration = next(line.strip() for line in header.splitlines() if " upgradeAllPrice(" in line)
widget_src = read("CvDLLWidgetData.cpp", args.expect_original)
start = widget_src.index("else if (kAction.getCommandType() == COMMAND_UPGRADE)")
start = widget_src.index("{", start)
widget = widget_src[start:widget_src.index("\n\t\t\telse if", start)]

cpp = r"""
#include <cassert>
#include <cstring>
#include <cwchar>
#include <string>

typedef long __int64;
typedef char RequireWideLong[(sizeof(__int64) == 8) ? 1 : -1];
enum UnitTypes { UNIT_FROM, UNIT_OTHER, UNIT_TO };
enum CommandTypes { COMMAND_UPGRADE };
enum CommerceTypes { COMMERCE_GOLD };
#define NEWLINE L"\n"

struct CvUnit {
    UnitTypes type;
    int quote;
    int gold;
    int xp;
    UnitTypes getUnitType() const { return type; }
    int getOwner() const { return 0; }
    bool canUpgrade(UnitTypes to, bool visible) const { return to == UNIT_TO && visible && gold >= quote; }
    int upgradePrice(UnitTypes to) const { assert(to == UNIT_TO); return quote; }
    int upgradeXPChange(UnitTypes to) const { assert(to == UNIT_TO); return xp; }
};
static CvUnit units[] = {{UNIT_FROM, 0, 0, -1}, {UNIT_FROM, 0, 0, -2},
                        {UNIT_OTHER, 0, 0, 0}, {UNIT_FROM, 0, 0, -5}};
static CvUnit* getUnit(int id) { return &units[id]; }
struct CvPlayer {
    @DECLARATION@
    int upgradeAllXPChange(UnitTypes, UnitTypes) const { return -3; }
};
static CvPlayer const& GET_PLAYER(int) { static CvPlayer owner; return owner; }
#define FOR_EACH_UNIT(p, owner) for (CvUnit const* p = units; p != units + 4; ++p)

struct CvWString : std::wstring {
    template<typename Price>
    void Format(const wchar_t* format, const wchar_t* newline, Price price, int icon) {
        // Check the MSVC format token and use the host CRT equivalence for rendering.
        assert(std::wcscmp(format, sizeof(Price) == sizeof(__int64) ? L"%s%I64d %c" : L"%s%d %c") == 0);
        wchar_t text[64];
        assert(std::swprintf(text, 64, L"%ls%ld %lc", newline,
                static_cast<long>(price), static_cast<wint_t>(icon)) >= 0);
        assign(text);
    }
};
typedef int IDInfo;
template<class T> struct CLLNode { T m_data; };
static CLLNode<IDInfo> selection[] = {{0}, {1}, {3}};
struct UI {
    CLLNode<IDInfo> const* headSelectionListNode() const { return selection; }
    CLLNode<IDInfo> const* nextSelectionListNode(CLLNode<IDInfo> const* p) const {
        return p == selection + 2 ? NULL : p + 1;
    }
};
struct Action {
    int getCommandType() const { return COMMAND_UPGRADE; }
    int getCommandData() const { return UNIT_TO; }
};
static struct Globals {
    Globals const& getInfo(CommandTypes) const { return *this; }
    Globals const& getInfo(CommerceTypes) const { return *this; }
    bool getAll() const { return true; }
    int getChar() const { return L'G'; }
} GC;
static struct GameText {
    void setBasicUnitHelp(std::wstring&, UnitTypes to) const { assert(to == UNIT_TO); }
} GAMETEXT;
struct Dll {
    std::wstring getText(const char* key, int loss) const {
        assert(std::strcmp(key, "TXT_KEY_MISC_LOST_XP_TOTAL") == 0 && loss == 3);
        return L"XP";
    }
};
static Dll dll;
static Dll const* gDLL = &dll;

@PLAYER@

static std::wstring tooltip(bool bAlt) {
    CvUnit const* pHeadSelectedUnit = units;
    CvWString szTempBuffer;
    std::wstring szBuffer;
    UI kUI;
    Action kAction;
    @WIDGET@
    return szBuffer;
}

int main(int argc, char** argv) {
    bool const wide = argc == 2;
    int const price = wide ? 1400000000 : 75;
    units[0].quote = units[1].quote = units[2].quote = units[3].quote = price;
    units[0].gold = units[1].gold = units[2].gold = price;
    units[3].gold = price - 1;
    std::wstring const result = tooltip(wide && std::strcmp(argv[1], "alt") == 0);
    assert(result == (wide ? L"\nXP\n2800000000 G" : L"\nXP\n150 G"));
    if (!wide)
        assert(tooltip(true) == result);
}
"""

with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "upgrade_tooltip.cpp"
    exe = Path(directory) / "upgrade_tooltip"
    path.write_text(cpp.replace("@DECLARATION@", declaration).replace("@PLAYER@", player)
                   .replace("@WIDGET@", widget))
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++03", "-fno-exceptions",
                    "-Wall", "-Wextra", "-Werror", "-pedantic",
                    "-fsanitize=undefined", "-fno-sanitize-recover=undefined",
                    str(path), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
    for mode in ("alt", "selected"):
        result = subprocess.run([str(exe), mode], capture_output=True, text=True)
        if args.expect_original:
            assert result.returncode != 0 and "signed integer overflow" in result.stderr, result.stderr
        else:
            assert result.returncode == 0, result.stderr

if args.expect_original:
    print("The exact previous Alt and selected-unit tooltips both overflowed.")
else:
    print("Both upgrade tooltips preserved 150 and 2800000000 gold with XP and eligibility checks.")
# XANA: 12-08-2026 Check upgrade tooltip totals above the per-unit price range (ChatGPT)
