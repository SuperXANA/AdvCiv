#!/usr/bin/env python3
"""Synthetic defeat attribution in archive v1. Run python3 tests/test_loop_attribution.py.

Exercise the shipped seed reader, including its legacy round trip, through
test_sqlite_seed. These checks describe today's evidence.
"""
from contextlib import closing
from pathlib import Path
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


def check(directory, name, game, expected, winner_head=SOMBRA):
    path = directory / (name + '.sqlite')
    with closing(seed.new_archive(path)) as db:
        archive = game.write(db, sealed=False)
        # The shared helper defaults iWarsBefore to zero. These histories have
        # no changes on a declaration turn, so a strict turn comparison suffices.
        for table in ('ParticipantPersonality', 'ParticipantControl'):
            db.execute('UPDATE ' + table + ' SET iWarsBefore = '
                       '(SELECT count(*) FROM War WHERE iStartTurn < iTurn)')
        seed.seal(db, archive)
        rows = tuple(db.iterdump())
    result = seed.same(directory, path, name)
    assert seed.counts_of(result)['used'] == 1
    leaders = {r[0]: tuple(r[1:4]) for r in seed.rows_of(result, 'leaders')}
    defeats = []
    for winner, victim, *values in seed.rows_of(result, 'pairs'):
        pair = dict(zip(seed.PAIR_COLUMNS, map(int, values)))
        counts = pair['iCapitulations'], pair['iConquests']
        if counts != (0, 0):
            assert leaders[victim] == (LUNA, MOON, 'AI')
            assert leaders[winner][0] == winner_head
            defeats.append(leaders[winner][1:] + counts)
    assert sorted(defeats) == sorted(expected), (name, defeats)
    return rows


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


def revived(directory):
    game, luna, sombra = duel()
    game.war(sombra, luna, turn=20, end='ELIMINATION', loser=luna)
    # A revival and another conquest on the same turn. Game.write assigns
    # distinct iEliminationIDs 0 and 1 even though the other columns match.
    game.die(luna, 25, taker=sombra)
    game.die(luna, 25, taker=sombra)
    game.participants[luna]['alive'] = 0
    check(directory, 'revived', game, [(FIRST, 'AI', 0, 2)])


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


def ambiguous_turn(directory, ending, decision_turn=25):
    """Two distinct play orders must serialize to exactly the same archive rows."""
    traces = {}
    for order in ('before', 'after'):
        game, luna, sombra = duel()
        game.war(sombra, luna, turn=20, utility=20)
        if order == 'before':
            game.face(sombra, SOMBRA, SECOND, decision_turn)
        # Last-city loss can precede recorded death by a turn. Only the
        # death and war end on turn 25 appear in the archive.
        at_defeat = next(r['personality'] for r in reversed(game.personalities)
                         if r['pid'] == sombra)
        game.wars[0].update(end=ending, loser=luna)
        if ending == 'ELIMINATION':
            game.die(luna, 25, taker=sombra)
            game.participants[luna]['alive'] = 0
        if order == 'after':
            game.face(sombra, SOMBRA, SECOND, decision_turn)
        credit = (FIRST, 'AI', 1, 0) if ending == 'CAPITULATION' else (SECOND, 'AI', 0, 1)
        traces[at_defeat] = check(directory, ending + str(decision_turn) + order, game, [credit])
    assert traces[FIRST] == traces[SECOND], ending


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
    print('Loop attribution passed (13 synthetic archives, three indistinguishable pairs)')
