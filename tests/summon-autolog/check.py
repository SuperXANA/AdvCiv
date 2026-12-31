#!/usr/bin/env python3
"""Exercise BUG Autolog's Python 2-compatible snapshot methods with sparse player IDs."""
from pathlib import Path
from types import SimpleNamespace
import time

source = (Path(__file__).resolve().parents[2] /
          'Assets/Python/Contrib/autologEventManager.py').read_text(encoding='ascii')


def methods(first, stop):
    start = source.index('\tdef ' + first + '(')
    return source[start:source.index('\tdef ' + stop + '(', start)]


# Avoid importing unrelated Civ IV extensions or Python 2-only methods.
exec('class Handler:\n' + methods('onLoadGame', 'onBeginPlayerTurn')
     + methods('onSetPlayerAlive', 'onCityBuilt') + methods('initStuff', 'logSliders'))


class Player:
    def __init__(self, slot):
        self.slot = slot
        self.attitudes = {}
        self.religion = -1
        self.civics = list(range(5))

    def isAlive(self):
        return self.slot in alive

    def getStateReligion(self):
        assert self.isAlive(), 'Dormant slot %d' % self.slot
        return self.religion

    def AI_getAttitude(self, other):
        assert self.isAlive() and other in alive and other != self.slot
        return self.attitudes.get(other, 0)

    def getCivics(self, option):
        assert self.isAlive()
        return self.civics[option]

    def getName(self, form=0):
        assert self.isAlive()
        return str(self.slot)

    getCivilizationShortDescription = getCivilizationAdjective = getName

    def getTeam(self):
        return self.slot

    def getNumCities(self):
        return 0


def info(value):
    return SimpleNamespace(getDescription=lambda: str(value))


alive = set(range(18))
ever = alive.copy()
players = [Player(i) for i in range(25)]
PyPlayer = players.__getitem__
game = SimpleNamespace(getActivePlayer=lambda: 0, countCivPlayersEverAlive=lambda: len(ever),
                       getGameTurn=lambda: 1, getMaxTurns=lambda: 0, getTurnYear=lambda turn: 1)
gc = SimpleNamespace(getMAX_CIV_PLAYERS=lambda: len(players), getPlayer=PyPlayer,
                     getGame=lambda: game, getActivePlayer=lambda: players[0],
                     getTeam=lambda team: SimpleNamespace(isHasMet=lambda other: True),
                     getAttitudeInfo=info, getCivicInfo=info, getReligionInfo=info)
AutologOpt = SimpleNamespace(isEnabled=lambda: False, isLogWar=lambda: False,
                             isLogReligion=lambda: True, isLogAttitude=lambda: True,
                             isLogCivics=lambda: True)
BugUtil = SimpleNamespace(getText=lambda key, args: (key, args), getPlainText=str)
messages = []
Logger = SimpleNamespace(writeLog=lambda message, **kw: messages.append(message),
                         writeLog_pending_flush=lambda: None, writeLog_pending=lambda *a, **k: None)
setLoggingOn = lambda state: None
isLoggingOn = lambda: True

log = Handler()
log.onGameStart([])
alive.add(21)
ever.add(21)
log.onSetPlayerAlive((21, True))
players[17].attitudes[1] = 2
log.onEndGameTurn([1])
assert messages == [('TXT_KEY_AUTOLOG_ATTITUDE_CHANGE', ('17 (17)', '1 (1)', '0', '2'))]

messages.clear()
players[21].attitudes[1] = 1
players[21].religion = 2
players[21].civics[4] = 6
log.onEndGameTurn([2])
assert messages == [
    ('TXT_KEY_AUTOLOG_RELIGION_CHANGE', ('21 (21)', 'TXT_KEY_AUTOLOG_NO_STATE_RELIGION', '2')),
    ('TXT_KEY_AUTOLOG_ATTITUDE_CHANGE', ('21 (21)', '1 (1)', '0', '1')),
    ('TXT_KEY_AUTOLOG_CIVIC_CHANGE', ('21(21)', '4', '6')),
]

# Elimination and same-turn reuse must not compare two different occupants.
messages.clear()
alive.remove(21)
log.onSetPlayerAlive((21, False))
log.checkStuff()
players[21] = Player(21)
alive.add(21)
log.onSetPlayerAlive((21, True))
log.onEndGameTurn([3])
assert not messages

alive.add(24)
ever.add(24)
log.onLoadGame([])
log.onEndGameTurn([4])
assert not messages
log.dumpStuff()
assert 'Attitude, 24, 21, 0, 0' in messages
print('Autolog sparse summon, elimination, reuse and reload checks passed')
