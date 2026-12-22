#!/usr/bin/env python3
"""Compare the DLL's SQL with two independent models of last-city losses.

Run python3 tests/test_revival_sql.py with Python 3.11+ and SQLite 3.37+
with image support. This test only needs the three C++ sources named below.
It simulates events delivered by a game. It implements no resurrection rule.
"""
from pathlib import Path
import random
import re
import sqlite3


DLL = Path(__file__).resolve().parents[1] / 'CvGameCoreDLL'


def source(name):
    text = (DLL / name).read_text(encoding='utf-8')
    text = re.sub(r'#ifdef SQL_EXAMPLE_COMMANDS.*?#endif // SQL_EXAMPLE_COMMANDS', '', text, flags=re.S)
    return re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S)


def join_literals(text):
    return ''.join(re.findall(r'"([^"]*)"', text))


def statement(file, key):
    rest = source(file).split('"' + key + '",', 1)[1]
    return join_literals(re.match(r'(?:\s*"[^"]*")+', rest).group())


SCHEMA = [(int(v), join_literals(sql)) for v, sql in
          re.findall(r'\{\s*(\d+)\s*,((?:\s*"[^"]*")+)\s*\}', source('CvGameDatabaseSchema.h'))]
LOSS = statement('CvSQLCommand.cpp', 'LastCityLossSet')
READ = statement('CvSQLStructs.cpp', 'EliminationNote')
ADD = statement('CvSQLCommand.cpp', 'EliminationAdd')
# Negative control from Build A, SQLEliminationData::queryNote.
BUILD_A = """SELECT count(*), ifnull(max(szCauseKey), ''), ifnull(max(iTakerParticipantID), -1)
FROM LastCityLoss WHERE iParticipantID = :iParticipantID AND iTurn BETWEEN :iTurn - 1 AND :iTurn
AND NOT EXISTS (SELECT 1 FROM Elimination
 WHERE Elimination.iParticipantID = LastCityLoss.iParticipantID
 AND Elimination.szCauseKey <> 'OTHER' AND Elimination.iTurn >= LastCityLoss.iTurn);"""


def fresh(version):
    db = sqlite3.connect(':memory:', isolation_level=None)
    db.execute('PRAGMA foreign_keys = ON')
    for v, sql in SCHEMA:
        if v <= version:
            db.execute(sql)
    db.executemany('INSERT INTO Participant VALUES(?,?,?, ?,0,NULL,0,0)',
                   [(i, i, 'L' + str(i), 'C' + str(i)) for i in range(5)])
    return db


def reload_image(db):
    data = db.serialize()
    db.close()
    db = sqlite3.connect(':memory:', isolation_level=None)
    db.execute('PRAGMA foreign_keys = ON')
    db.deserialize(data)
    return db


def read(db, who, turn, sql=READ):
    n, cause, taker = db.execute(sql, dict(iParticipantID=who, iTurn=turn)).fetchone()
    assert n in (0, 1)
    return (cause, taker) if n else None


def save_death(db, who, turn, note, confirmed=True):
    cause, taker = note or ('OTHER', -1)
    db.execute(ADD, dict(iParticipantID=who, iTurn=turn, szCauseKey=cause,
                         iTakerParticipantID=taker, iScore=9, bConfirmed=int(confirmed)))


def test_build_a():
    db = fresh(3)
    for turn, taker, expected in [(40, 3, 3), (40, 2, None), (41, 2, 2)]:
        db.execute("INSERT OR REPLACE INTO LastCityLoss VALUES (1,?, 'CONQUERED',?)", (turn, taker))
        got = read(db, 1, turn, BUILD_A)
        assert got == (None if expected is None else ('CONQUERED', expected))
        save_death(db, 1, turn, got)
    db.close()


def test_revival_sql():
    db = fresh(4)
    # Model A consumes a single pending record on *any* death.
    pending = {}
    # Model B appends uniquely numbered losses. Only the newest for each
    # participant can be credited, even if older losses were never used.
    events, latest, closed = [], {}, set()
    expected_rows = []
    saves = 0

    def loss(who, turn, taker, cause='CONQUERED'):
        db.execute(LOSS, dict(iParticipantID=who, iTurn=turn, szCauseKey=cause, iTakerPlayerID=taker))
        pending[who] = (turn, cause, taker)
        latest[who] = len(events)
        events.append((turn, cause, taker))

    def death(who, turn, has_city=False, confirmed=True):
        def usable(event):
            if not has_city and event and turn - 1 <= event[0] <= turn:
                return event[1:]
            return None
        consumed = usable(pending.get(who))
        seq = latest.get(who)
        numbered = usable(events[seq]) if seq is not None and seq not in closed else None
        got = None if has_city else read(db, who, turn)
        assert got == consumed == numbered, (len(events), who, turn, got, consumed, numbered)
        if not confirmed and got is None:
            return
        save_death(db, who, turn, got, confirmed)
        pending.pop(who, None)
        if seq is not None:
            closed.add(seq)
        cause, taker = consumed or ('OTHER', -1)
        expected_rows.append((len(expected_rows), turn, who, cause, None if taker < 0 else taker, 9, int(confirmed)))
        assert read(db, who, turn) is None

    # A hypothetical Pimedasus restoration returns the same participant
    # between deaths. The last return has only a unit and no new loss.
    for taker in (3, 2, 2):
        loss(1, 40, taker)
        db = reload_image(db)
        saves += 1
        death(1, 40)
    death(1, 40)
    assert [r[4] for r in expected_rows] == [3, 2, 2, None]

    # Deterministic interleavings. A death without a fresh loss models
    # destruction or a unit-only revival. An event may replace another.
    rng = random.Random(20261222)
    turn = 40
    for _ in range(4096):
        who = rng.randrange(5)
        op = rng.randrange(10)
        if op <= 4:
            taker = rng.choice([i for i in range(-1, 5) if i != who])
            loss(who, turn, taker, 'CEDED' if op == 0 else 'CONQUERED')
        elif op <= 7:
            death(who, turn, has_city=(op == 7))
        elif op == 8:
            turn += 1
        else:
            db = reload_image(db)
            saves += 1
    # An ending catches one last loss after a confirmed death. Repeating
    # the unconfirmed scan must not create a second row.
    death(1, turn)
    loss(1, turn, 3)
    death(1, turn + 1, confirmed=False)
    death(1, turn + 1, confirmed=False)
    assert db.execute('SELECT * FROM Elimination ORDER BY iEliminationID').fetchall() == expected_rows
    assert db.execute('PRAGMA integrity_check').fetchone() == ('ok',)
    assert not db.execute('PRAGMA foreign_key_check').fetchall()
    db.close()
    print(f'{len(events)} losses, {len(expected_rows)} deaths, {saves} image reloads. Both models agree.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    test_build_a()
    print('Build A reproduced the missing second credit on turn 40.')
    test_revival_sql()
