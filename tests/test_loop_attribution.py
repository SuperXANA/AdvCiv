#!/usr/bin/env python3
"""Defeat attribution in v1 through v3 archives. Run python3 tests/test_loop_attribution.py.

Exercise the shipped seed reader, including its legacy round trip, through
test_sqlite_seed. These checks describe today's evidence.
"""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

import test_sqlite_seed as seed


LUNA, SOMBRA = 'LEADER_LUNA', 'LEADER_SOMBRA'
# Distinct synthetic personality keys, as in a randomized assignment.
MOON, FIRST, SECOND, THIRD = 'LEADER_MOON', 'LEADER_FIRST', 'LEADER_SECOND', 'LEADER_THIRD'


def duel():
    game = seed.Game('0000000000000001', end=100)
    luna = game.join(0, LUNA, personality=MOON)
    sombra = game.join(1, SOMBRA, personality=FIRST)
    game.meet(luna, sombra)
    return game, luna, sombra


def write_marks(db, archive, war_marks=(), death_marks=(), version=2):
    db.execute('UPDATE Game SET iGameSchemaVersion = ? WHERE iArchiveID = ?',
               ({2: 7, 3: 8}[version], archive))
    for table, pk, marks in [('War', 'iWarID', war_marks),
                             ('Elimination', 'iEliminationID', death_marks)]:
        for i, mark in enumerate(marks):
            result = db.execute(f'UPDATE {table} SET iPersonalitiesBefore = ? '
                                f'WHERE iArchiveID = ? AND {pk} = ?', (mark, archive, i))
            assert result.rowcount == 1
    seed.seal(db, archive, version)


def check(directory, name, game, expected, winner_head=SOMBRA, *,
          war_marks=(), death_marks=(), victim_face=MOON):
    path = directory / (name + '.sqlite')
    with closing(seed.new_archive(path)) as db:
        archive = game.write(db, sealed=False)
        # The shared helper defaults iWarsBefore to zero. These histories have
        # no changes on a declaration turn, so a strict turn comparison suffices.
        for table in ('ParticipantPersonality', 'ParticipantControl'):
            db.execute('UPDATE ' + table + ' SET iWarsBefore = '
                       '(SELECT count(*) FROM War WHERE iStartTurn < iTurn)')
        if war_marks or death_marks:
            seed.upgrade_archive(db)
            write_marks(db, archive, war_marks, death_marks)
        else:
            seed.seal(db, archive)
        rows = tuple(db.iterdump())
    result = seed.same(directory, path, name)
    assert seed.counts_of(result)['used'] == 1
    assert sorted(defeats_of(result, winner_head, victim_face)) == sorted(expected), name
    return rows


def defeats_of(result, winner_head=SOMBRA, victim_face=MOON):
    leaders = {r[0]: tuple(r[1:4]) for r in seed.rows_of(result, 'leaders')}
    defeats = []
    for winner, victim, *values in seed.rows_of(result, 'pairs'):
        pair = dict(zip(seed.PAIR_COLUMNS, map(int, values)))
        counts = pair['iCapitulations'], pair['iConquests']
        if counts != (0, 0):
            assert leaders[victim] == (LUNA, victim_face, 'AI')
            assert leaders[winner][0] == winner_head
            defeats.append(leaders[winner][1:] + counts)
    return defeats


def two_defeats(directory):
    game, luna, sombra = duel()
    # An evaluated surrender at 25, then a separate conquest at 65.
    # War.ELIMINATION and Elimination.CONQUERED record the same death.
    game.war(sombra, luna, turn=20, utility=20, end='CAPITULATION', loser=luna)
    game.face(sombra, SOMBRA, SECOND, 40)
    game.war(sombra, luna, turn=60, utility=30, end='ELIMINATION', loser=luna)
    game.die(luna, 65, taker=sombra)
    game.participants[luna]['alive'] = 0
    check(directory, 'split', game, [(FIRST, 'AI', 1, 0), (SECOND, 'AI', 0, 1)])

    # A change after BOTH defeats moves only the conquest to the newest row.
    game.face(sombra, SOMBRA, THIRD, 80)
    check(directory, 'later', game, [(FIRST, 'AI', 1, 0), (THIRD, 'AI', 0, 1)])
    # Both sides originally present, one more personality at the later capture.
    check(directory, 'later-v2', game, [(FIRST, 'AI', 1, 0), (SECOND, 'AI', 0, 1)],
          war_marks=(2,), death_marks=(3,))
    # A game upgraded with both events already recorded keeps its old credits.
    check(directory, 'later-upgraded', game, [(FIRST, 'AI', 1, 0), (THIRD, 'AI', 0, 1)],
          war_marks=(None,), death_marks=(None,))


def no_evaluation(directory):
    game, luna, sombra = duel()
    game.participants[sombra]['human'] = 1
    game.control(sombra, 0, 'HUMAN')
    game.war(luna, sombra, turn=20, end='CAPITULATION', loser=luna)
    game.control(sombra, 40, 'AI')
    game.face(sombra, SOMBRA, SECOND, 50)
    # The winner was human at surrender. The only bucket is for the entire
    # game, and without an evaluation even the target uses its newest face.
    check(directory, 'handoff', game, [(SECOND, 'MIXED', 1, 0)])
    check(directory, 'handoff-v2', game, [(FIRST, 'MIXED', 1, 0)], war_marks=(2,))


def evaluated_target(directory):
    # Luna declares at 20, Sombra changes at 22, Luna surrenders at 25,
    # Sombra changes again at 40. SECOND is the actual face at surrender.
    for against_master in (False, True):
        game, luna, sombra = duel()
        against = sombra
        if against_master:
            # Sombra was a vassal at evaluation and independent by the peace.
            # The archive records the evaluated side, not the vassal timeline.
            against = game.join(2, 'LEADER_MASTER')
            game.meet(luna, against)
            game.meet(sombra, against)
        game.war(luna, sombra, turn=20, utility=20, against=against,
                 end='CAPITULATION', loser=luna)
        if against_master:
            game.war(luna, against, turn=20, cause='FOLLOWER', plan='DOGPILE', end='PEACE')
        game.face(sombra, SOMBRA, SECOND, 22)
        game.face(sombra, SOMBRA, THIRD, 40)
        # Only an evaluation of Sombra himself supplies his old face.
        if against_master:
            check(directory, 'master', game, [(THIRD, 'AI', 1, 0)])
        else:
            check(directory, 'target', game, [(FIRST, 'AI', 1, 0)])
        check(directory, 'master-v2' if against_master else 'target-v2', game,
              [(SECOND, 'AI', 1, 0)], war_marks=(len(game.personalities) - 1,))


def revived(directory):
    game, luna, sombra = duel()
    game.war(sombra, luna, turn=20, end='ELIMINATION', loser=luna)
    # A revival and another conquest on the same turn. Game.write assigns
    # distinct iEliminationIDs 0 and 1 even though the other columns match.
    game.die(luna, 25, taker=sombra)
    game.die(luna, 25, taker=sombra)
    game.participants[luna]['alive'] = 0
    check(directory, 'revived', game, [(FIRST, 'AI', 0, 2)])
    game.face(sombra, SOMBRA, SECOND, 25)
    check(directory, 'revived-v2', game, [(FIRST, 'AI', 0, 1), (SECOND, 'AI', 0, 1)],
          death_marks=(2, 3))


def replaced_head(directory):
    # A deliberately hypothetical in-place head swap. Distinct keys protect
    # Prime only if the seed has attributed the deed to the right head.
    game = seed.Game('0000000000000002', end=100)
    luna = game.join(0, LUNA, personality=MOON, alive=0)
    conqueror = game.join(1, 'LEADER_PIMEDASUS')
    game.meet(luna, conqueror)
    game.war(conqueror, luna, turn=20, end='ELIMINATION', loser=luna)
    game.die(luna, 25, taker=conqueror)
    game.face(conqueror, 'LEADER_TWILIGHT', 'LEADER_TWILIGHT', 40)
    check(directory, 'new-head', game, [('LEADER_TWILIGHT', 'AI', 0, 1)],
          winner_head='LEADER_TWILIGHT')
    check(directory, 'new-head-v2', game, [('LEADER_PIMEDASUS', 'AI', 0, 1)],
          winner_head='LEADER_PIMEDASUS', death_marks=(2,))


def ambiguous_turn(directory, ending, decision_turn=25):
    """Two orders indistinguishable in v1 must be distinguishable in v2."""
    traces = {}
    marked = {}
    for order in ('before', 'after'):
        game, luna, sombra = duel()
        game.war(sombra, luna, turn=20, utility=20)
        if order == 'before':
            game.face(sombra, SOMBRA, SECOND, decision_turn)
        # Last-city loss can precede recorded death by a turn. Only the
        # death and war end on turn 25 appear in the archive.
        at_defeat = next(r['personality'] for r in reversed(game.personalities)
                         if r['pid'] == sombra)
        mark = len(game.personalities)
        game.wars[0].update(end=ending, loser=luna)
        if ending == 'ELIMINATION':
            game.die(luna, 25, taker=sombra)
            game.participants[luna]['alive'] = 0
        if order == 'after':
            game.face(sombra, SOMBRA, SECOND, decision_turn)
        credit = (FIRST, 'AI', 1, 0) if ending == 'CAPITULATION' else (SECOND, 'AI', 0, 1)
        name = ending + str(decision_turn) + order
        traces[at_defeat] = check(directory, name, game, [credit])
        marks = dict(war_marks=(mark,)) if ending == 'CAPITULATION' else dict(death_marks=(mark,))
        marked[at_defeat] = check(directory, name + '-v2', game,
                                  [(at_defeat,) + credit[1:]], **marks)
    assert traces[FIRST] == traces[SECOND], ending
    assert marked[FIRST] != marked[SECOND], ending


def changed_on_both_sides(directory):
    """Use two intermediate faces absent from the evaluation and the final roster."""
    game, luna, sombra = duel()
    game.war(sombra, luna, turn=20, utility=99, target_utility=-30,
             end='CAPITULATION', loser=luna)
    game.face(luna, LUNA, 'ECLIPSE', 22)
    game.face(sombra, SOMBRA, SECOND, 23)
    game.join(2, 'UNRELATED', turn=24)
    mark = len(game.personalities)
    game.war(sombra, luna, turn=60, end='ELIMINATION', loser=luna)
    game.die(luna, 65, taker=sombra)
    # A revival and new assignments after the two events.
    game.face(luna, LUNA, 'DAWN', 80)
    game.face(sombra, SOMBRA, THIRD, 81)
    check(directory, 'both', game, [(SECOND, 'AI', 1, 1)], victim_face='ECLIPSE',
          war_marks=(mark,), death_marks=(mark,))
    # Zero means attribution was withheld. It must never fall back to the newest face.
    check(directory, 'withheld', game, [], war_marks=(0,), death_marks=(0,))


def incomplete_keys(directory):
    for missing in ('row', 'head', 'personality'):
        game, luna, sombra = duel()
        if missing == 'row':
            game.personalities.pop()
        game.war(sombra, luna, turn=20, utility=99, end='CAPITULATION', loser=luna)
        if missing == 'head':
            game.face(luna, None, 'ECLIPSE', 22)
        elif missing == 'personality':
            game.face(sombra, SOMBRA, None, 22)
        mark = len(game.personalities)
        game.die(luna, 65, taker=sombra)
        # A later complete row cannot establish either party's earlier identity.
        game.face(luna, LUNA, 'DAWN', 80)
        game.face(sombra, SOMBRA, THIRD, 81)
        check(directory, 'missing-' + missing, game, [], war_marks=(mark,), death_marks=(mark,))


def mixed_versions(directory):
    path = directory / 'mixed.sqlite'
    game, luna, sombra = duel()
    game.war(sombra, luna, turn=20, utility=99, end='CAPITULATION', loser=luna)
    game.face(sombra, SOMBRA, SECOND, 22)
    game.war(sombra, luna, turn=60, end='ELIMINATION', loser=luna)
    game.die(luna, 65, taker=sombra)
    game.participants[luna]['alive'] = 0
    game.face(sombra, SOMBRA, THIRD, 80)
    with closing(seed.new_archive(path)) as db:
        legacy = game.write(db)
        seed.upgrade_archive(db)
        # Version 1 never covered the added columns. Edits to them must be ignored.
        for table in ('War', 'Elimination'):
            db.execute(f'UPDATE {table} SET iPersonalitiesBefore = 0')
        game.game_id = '0000000000000002'
        current = game.write(db, sealed=False)
        write_marks(db, current, (3,), (3,))
    before = path.read_bytes()
    result = seed.same(directory, path, 'read-only mixed archive', writable=0)
    assert before == path.read_bytes()
    assert seed.counts_of(result)['used'] == 2
    old = [(FIRST, 'AI', 1, 0), (THIRD, 'AI', 0, 1)]
    assert sorted(defeats_of(result)) == sorted(old + [(SECOND, 'AI', 1, 1)])
    for table in ('War', 'Elimination'):
        for bad in (2, -1, 100, 'invalid'):
            with closing(sqlite3.connect(path, isolation_level=None)) as db:
                db.execute(f'UPDATE {table} SET iPersonalitiesBefore = ? '
                           'WHERE iArchiveID = ? AND iPersonalitiesBefore IS NOT NULL', (bad, current))
                if bad != 2:  # First try a valid value under the old hash, then reseal bad values.
                    seed.seal(db, current, 2)
            result = seed.same(directory, path, f'invalid {table} mark {bad}', accept={legacy})
            assert seed.counts_of(result)['changed'] == 1
            assert sorted(defeats_of(result)) == sorted(old)
            with closing(sqlite3.connect(path, isolation_level=None)) as db:
                write_marks(db, current, (3,), (3,))


def agreement_record(directory):
    """A v3 record keeps v2 defeat attribution through two personality changes."""
    path = directory / 'agreements.sqlite'
    game, luna, sombra = duel()
    game.war(sombra, luna, turn=20, utility=20, end='CAPITULATION', loser=luna)
    game.face(sombra, SOMBRA, SECOND, 40)
    game.war(sombra, luna, turn=60, utility=30, end='ELIMINATION', loser=luna)
    game.die(luna, 65, taker=sombra)
    game.participants[luna]['alive'] = 0
    game.face(sombra, SOMBRA, THIRD, 80)
    with closing(seed.new_archive(path)) as db:
        archive = game.write(db, sealed=False)
        seed.upgrade_archive(db, 3)
        for table in ('ParticipantPersonality', 'ParticipantControl'):
            db.execute('UPDATE ' + table + ' SET iWarsBefore = '
                       '(SELECT count(*) FROM War WHERE iStartTurn < iTurn)')
        db.execute("INSERT INTO AgreementCoverage VALUES (?, 0, 'NEW_GAME')", (archive,))
        db.execute("INSERT INTO Agreement VALUES (?, 0, 'OPEN_BORDERS', 0, 1, 10, 'TRANSITION')",
                   (archive,))
        db.execute('INSERT INTO AgreementIdentity VALUES (?, 0, 0, 10, ?, ?, 2)',
                   (archive, luna, sombra))
        db.execute("INSERT INTO AgreementEnd VALUES (?, 0, 20, 'WAR')", (archive,))
        write_marks(db, archive, (2,), (3,), version=3)
    result = seed.same(directory, path, 'v3 agreements', writable=0)
    assert sorted(defeats_of(result)) == [(FIRST, 'AI', 1, 0), (SECOND, 'AI', 0, 1)]
    # Each new projection must be covered by the native record check.
    for table, column in [('AgreementCoverage', 'iFromTurn'), ('Agreement', 'iStartTurn'),
                          ('AgreementIdentity', 'iPersonalitiesBefore'), ('AgreementEnd', 'iEndTurn')]:
        with closing(sqlite3.connect(path, isolation_level=None)) as db:
            db.execute(f'UPDATE {table} SET {column} = {column} + 1')
        changed = seed.same(directory, path, 'changed ' + table, writable=0)
        assert seed.counts_of(changed)['changed'] == 1 and not defeats_of(changed)
        with closing(sqlite3.connect(path, isolation_level=None)) as db:
            db.execute(f'UPDATE {table} SET {column} = {column} - 1')


if __name__ == '__main__':
    with TemporaryDirectory(prefix='advciv-loop-attribution-') as temporary:
        root = Path(temporary)
        seed.build(root)
        two_defeats(root)
        no_evaluation(root)
        evaluated_target(root)
        revived(root)
        replaced_head(root)
        ambiguous_turn(root, 'CAPITULATION')
        ambiguous_turn(root, 'ELIMINATION')
        ambiguous_turn(root, 'ELIMINATION', 24)
        changed_on_both_sides(root)
        incomplete_keys(root)
        mixed_versions(root)
        agreement_record(root)
    print('Loop attribution passed (v1, v2, v3, mixed, same-turn order, revival and integrity)')
