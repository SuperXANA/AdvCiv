#!/usr/bin/env python3
"""Check the Partner Diplomacy selector and veto binding call counts."""
import argparse
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import warnings
import xml.etree.ElementTree as ET

with warnings.catch_warnings():
    warnings.simplefilter("ignore", DeprecationWarning)
    from lib2to3.refactor import RefactoringTool


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "Assets/Python/CvDiplomacy.py"
CIV_VETO = "OtherNotCivilizationTypes"
LEADER_VETO = "OtherNotLeaderHeadTypes"
OUR_CIV, OUR_LEADER = 1, 3
THEIR_CIV, THEIR_LEADER = 2, 0
COMMENT = 7
METHODS = ("addUserComment", "setAIComment", "getDiplomacyComment",
           "setLastResponseID", "getLastResponseID", "isUsed", "filterUserResponse")


def roster_count(path, node):
    root = ET.parse(ROOT / "Assets/XML/Civilizations" / path)
    return len(list(root.iterfind(".//{*}" + node)))


CIVS = roster_count("CIV4CivilizationInfos.xml", "CivilizationInfo")
LEADERS = roster_count("CIV4LeaderHeadInfos.xml", "LeaderHeadInfo")


def compile_methods(path):
    source = path.read_text(encoding="utf-8") + "\n"
    # Parse the complete original Python-2-style module, including print
    # statements. Convert those statements only to execute selected actual
    # methods under the host Python 3. This does not run Civ IV's interpreter.
    parser = RefactoringTool(["lib2to3.fixes.fix_print"])
    source = str(parser.refactor_string(source, str(path)))
    methods = []
    for name in METHODS:
        start = source.index("\tdef " + name)
        end = source.find("\n\tdef ", start + 1)
        methods.append(source[start:end if end != -1 else len(source)])
    return compile("class Selector:\n" + "\n".join(methods), str(path), "exec")


class Info:
    def __init__(self, rows):
        self.rows = rows
        self.calls = Counter()

    def getNumResponses(self):
        return len(self.rows)

    def getNumDiplomacyText(self, row):
        return len(self.rows[row]["text"])

    def getDiplomacyText(self, row, item):
        return self.rows[row]["text"][item]

    def __getattr__(self, getter):
        assert getter.startswith("get")
        name = getter[3:]

        def matches(row, value):
            self.calls[name] += 1
            if name in (CIV_VETO, LEADER_VETO):
                # Mirrors the active and legacy binding's invalid/absent case.
                limit = CIVS if name == CIV_VETO else LEADERS
                if not 0 <= value < limit:
                    return False
            return value in self.rows[row].get(name, ())

        return matches


def make_player(civ, leader):
    return SimpleNamespace(getCivilizationType=lambda: civ, getLeaderType=lambda: leader,
                           AI_getAttitude=lambda player: 1, getPower=lambda: 100)


def run_case(code, rows, mode, ours, theirs=1, roll=0):
    info = Info(rows)
    async_calls, rendered, after = [], [], []

    def draw(n, label):
        async_calls.append((n, label))
        return roll

    env = dict(
        gc=SimpleNamespace(
            getPlayer=lambda e: make_player(THEIR_CIV, THEIR_LEADER),
            getActivePlayer=lambda: make_player(*ours),
            getNumCivilizationInfos=lambda: CIVS, getNumLeaderHeadInfos=lambda: LEADERS,
            getDiplomacyInfo=lambda e: info if e == COMMENT else None,
            getASyncRand=lambda: SimpleNamespace(get=draw),
        ),
        CyGame=lambda: SimpleNamespace(getActivePlayer=lambda: 0),
        AttitudeTypes=SimpleNamespace(NUM_ATTITUDE_TYPES=3),
        DiplomacyPowerTypes=SimpleNamespace(
            NUM_DIPLOMACYPOWER_TYPES=3, DIPLOMACYPOWER_STRONGER=0,
            DIPLOMACYPOWER_WEAKER=1, DIPLOMACYPOWER_EQUAL=2,
        ),
        true=True, false=False, DebugLogging=False,
    )
    exec(code, env)
    selector = env["Selector"]()
    selector.iLastResponseID = -1
    selector.diploScreen = SimpleNamespace(
        getWhoTradingWith=lambda: theirs,
        setAIString=lambda line, args: rendered.append(("ai", line, args)),
        setAIComment=lambda e: after.append(("ai_comment", e)),
        addUserComment=lambda e, d1, d2, line, args: rendered.append(
            ("user", e, d1, d2, line, args)),
    )
    selector.getCommentID = lambda e: COMMENT
    selector.determineResponses = lambda e: after.append(("responses", e))
    selector.performHeadAction = lambda e: after.append(("animation", e))
    if mode == "ai":
        selector.setAIComment(COMMENT, "token")
    elif mode == "user":
        selector.addUserComment("USER_COMMENTS", 11, 12, "token")
    else:
        rendered.append(("lookup", selector.getDiplomacyComment(COMMENT)))
    return (rendered, after, async_calls, selector.getLastResponseID(),
            (info.calls[CIV_VETO], info.calls[LEADER_VETO]))


def row(label="line", **masks):
    return dict(text=(label,), **masks)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--negative-control", type=Path, help="Previous CvDiplomacy.py")
    args = cli.parse_args()
    current = compile_methods(SOURCE)
    old = compile_methods(args.negative_control) if args.negative_control else None
    # Each tuple gives the old and current binding call counts independently
    # of the semantics assertions below.
    cases = [
        ("absent vetoes", [row()], "lookup", (OUR_CIV, OUR_LEADER), 1, 0,
         "line", 1, (CIVS, LEADERS), (1, 1)),
        ("current civilization veto", [row(**{CIV_VETO: (OUR_CIV,)})],
         "lookup", (OUR_CIV, OUR_LEADER), 1, 0, "", 0, (OUR_CIV + 2, 0), (1, 0)),
        ("current leader veto", [row(**{LEADER_VETO: (OUR_LEADER,)})],
         "lookup", (OUR_CIV, OUR_LEADER), 1, 0, "", 0, (CIVS, OUR_LEADER + 2), (1, 1)),
        ("other IDs vetoed", [row(**{CIV_VETO: (CIVS-1,), LEADER_VETO: (LEADERS-1,)})],
         "ai", (OUR_CIV, OUR_LEADER), 1, 0, "line", 1, (CIVS+1, LEADERS+1), (1, 1)),
        ("invalid active IDs keep nonmatch", [row(**{CIV_VETO: (OUR_CIV,), LEADER_VETO: (OUR_LEADER,)})],
         "user", (-1, LEADERS), 1, 0, "line", 1, (OUR_CIV+2, OUR_LEADER+2), (1, 1)),
        ("allowlists win before ineligible row", [row(OtherCivilizationTypes=(THEIR_CIV,)),
                                                 row(OtherLeaderHeadTypes=(THEIR_LEADER,))],
         "lookup", (OUR_CIV, OUR_LEADER), 1, 0, "", 0, (CIVS, 0), (1, 0)),
        ("veto leaves filtered render choices", [row("excluded", **{CIV_VETO: (OUR_CIV,)}),
                                                 row("first"), row("second")],
         "user", (OUR_CIV, OUR_LEADER), 1, 1, "second", 2,
         (OUR_CIV + 2 + 2*CIVS, 2*LEADERS), (3, 2)),
        ("no interlocutor", [row()], "lookup", (OUR_CIV, OUR_LEADER), -1, 0,
         "", 0, (0, 0), (0, 0)),
    ]
    for name, rows, mode, ours, theirs, roll, line, n, old_calls, calls in cases:
        actual = run_case(current, rows, mode, ours, theirs, roll)
        rendered, after, draws, last, count = actual
        assert count == calls, (name, "current", count, calls)
        assert draws == ([(n, "Python Diplomacy ASYNC")] if n else []), name
        assert last == (roll if n else -1), name
        if mode == "ai":
            assert rendered == [("ai", line, ("token",))], name
            assert after == [("ai_comment", COMMENT), ("responses", COMMENT),
                             ("animation", COMMENT)], name
        elif mode == "user":
            assert rendered == [("user", COMMENT, 11, 12, line, ("token",))], name
        else:
            assert rendered == [("lookup", line)], name
        if old:
            control = run_case(old, rows, mode, ours, theirs, roll)
            assert control[:-1] == actual[:-1], (name, "selection changed")
            assert control[-1] == old_calls, (name, "old", control[-1], old_calls)
    print("%d Python-2-compatible source cases passed. Empty masks use 2 veto calls, previously %d."
          % (len(cases), CIVS + LEADERS))
    if old:
        print("Negative control confirmed the previous scans and identical rendered/RNG results.")


if __name__ == "__main__":
    main()
