"""Run a disposable Fire and Ice comparison using the production v1 schema."""

from contextlib import closing
from pathlib import Path
import re
import sqlite3
import xml.etree.ElementTree as ET

from experiment import AGGREGATE, read_archive, transaction
from policy import Identity, summary

ROOT = Path(__file__).resolve().parents[3]
STORE = ROOT / "CvGameCoreDLL/RememberedConflictStore.cpp"
XML = ROOT / "Assets/XML"
A, N = "LEADER_AQASHA", "LEADER_NERATH"
FIRE, ICE = "LEADERPERSONALITY_AQASHA", "LEADERPERSONALITY_NERATH"
CHILD = "LEADERPERSONALITY_AQASHA_EXPERIMENT"  # synthetic, never added to MLPCiv


def schema(db):
    source = STORE.read_text(encoding="utf-8")
    body = source.split('return exec("BEGIN IMMEDIATE;"', 1)[1].split('");', 1)[0]
    sql = "BEGIN IMMEDIATE;" + "".join(re.findall(r'"([^"]*)"', body + '"'))
    if not sql.endswith("COMMIT;") or AGGREGATE not in re.sub(r'"\s*"', '', source):
        raise ValueError("review the changed production SQL before running fixtures")
    db.executescript(sql)


def complete(db, game, scores, wars=()):
    """Minimal replay of finishGame's first-completion gate on synthetic data."""
    db.execute("BEGIN IMMEDIATE")
    try:
        db.execute("INSERT OR IGNORE INTO rc_games(game_id) VALUES(?)", (game,))
        if db.execute("SELECT changes()").fetchone() == (1,):
            db.executemany("INSERT INTO rc_scores VALUES(?,?,?,?)",
                           ((game,) + row for row in scores))
            db.executemany("INSERT INTO rc_wars VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                           ((game, i) + row for i, row in enumerate(wars)))
        db.execute("COMMIT")
    except BaseException:
        db.execute("ROLLBACK")
        raise


def xml_root(path):
    root = ET.parse(path).getroot()
    for node in root.iter():
        node.tag = node.tag.split("}")[-1]
    return root


def weights():
    defines = xml_root(XML / "AI_Variables_GlobalDefines.xml")
    return tuple(int(next(node.findtext("iDefineIntVal") for node in defines.iter("Define")
                          if node.findtext("DefineName") == "UWAI_WEIGHT_" + aspect))
                 for aspect in ("REMEMBERED_CONFLICT", "MULTIVERSAL_CONFLICT"))


def fire_and_ice():
    """Unweighted character scores for this one conflict, one-member teams."""
    root = xml_root(XML / "Civilizations/CIV4MultiversalConflicts.xml")
    conflict, = [c for c in root.findall("Conflict") if c.findtext("Type") == "CONFLICT_FIRE_AND_ICE"]
    sides = {p.findtext("LeaderType"): (p.findtext("SideType"), int(p.findtext("iWarUtility")))
             for p in conflict.findall("Participant")}
    if sides[A][0] != "FIRE" or sides[N][0] != "ICE":
        raise ValueError("review the changed Fire and Ice sides")
    return {(a, b): value for a, (side, value) in sides.items()
            for b, (other, _) in sides.items() if side != other}


def main():
    weight, lore_weight = weights()
    if lore_weight != 100:
        raise ValueError("this one-member demonstration expects the default lore weight")
    lore = fire_and_ice()
    ids = Identity(live=set(Identity().live) | {CHILD}, parents={CHILD: FIRE})
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
        schema(db)
        complete(db, "first", [(A, N, 40)], [(A, N, 23, 17, 4, 40, 1, 0, 0)])
        print(f"{len(ids.live)-1} original identities, {weight}% memory, {lore_weight}% lore")
        old = read_archive(db)
        report = transaction(db, ids, pair=(FIRE, ICE), weight=weight)
        print("Legacy query", summary(old.evidence((A, N)), weight))
        for policy in ("separate", "aliases", "migrated"):
            print(policy, report[policy])
        print("Fire and Ice, both directions", lore[A, N], lore[N, A])
        current = read_archive(db)
        print("Swapped assignments, same characters",
              summary(current.evidence((ICE, FIRE)), weight), "lore", lore[A, N])
        def child_result(label, cohort):
            report = transaction(db, ids, pair=(CHILD, ICE), weight=weight,
                                 seed=((FIRE, ICE), cohort))
            print(label, "independent", report["aliases"], "seeded", report["with_seed"])

        child_result("Parent only", {"first"})
        complete(db, "second", [(CHILD, ICE, -20)])
        child_result("Child game", {"first"})
        # Stress the precedence rule even if the cohort contains a shared game.
        complete(db, "shared", [(FIRE, ICE, 40), (CHILD, ICE, 0)])
        child_result("Overlap with direct peace", {"first", "shared"})


if __name__ == "__main__":
    main()
