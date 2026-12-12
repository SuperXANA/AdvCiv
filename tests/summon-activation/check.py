#!/usr/bin/env python3
"""Exercise the DLL's summon and turn gates with deterministic C++03 engine substitutes."""
import os
from pathlib import Path
import subprocess
import tempfile

here = Path(__file__).resolve().parent
dll = here.parents[1] / "CvGameCoreDLL"
player = (dll / "CvPlayer.cpp").read_text()
game = (dll / "CvGame.cpp").read_text()


def span(source, start, stop):
    a = source.index(start)
    return source[a:source.index(stop, a)]


def method(signature):
    return span(player, signature, '\n}\n') + '\n}\n'


def entry(signature, stop):
    return span(method(signature).split('{', 1)[1], '\n', stop)


# Keep the code that decides whether to dispatch a turn. Substitute engine calls,
# UI, cache internals and unrelated game work with counters in the test driver.
alive = method('void CvPlayer::setAlive(')
turn = method('void CvPlayer::setTurnActive(bool')
apply = method('void CvPlayer::applyEvent(')
assert 'setTurnActive(bool bNewValue, bool bDoTurn = true)' in (dll / 'CvPlayer.h').read_text()
assert 'GET_PLAYER(eNewPlayer).initInGame(eNewPlayer);' in game
assert 'setAlive(true);' in method('bool CvPlayer::initOtherData()')
init = method('void CvPlayer::initInGame(')
assert init.index('reset(eID)') < init.index('initOtherData()') < init.index('colonyCreated') < init.index('AI().AI_init()')
assert 'kLoopPlayer.setTurnActive(true);' in game
assert 'isInitializingSummon()' in method('void CvPlayer::verifyAlive()')
for signature, expected in [
        ('int CvPlayer::getEventTriggerWeight(', 'return 0;'),
        ('EventTriggeredData* CvPlayer::initTriggeredData(', 'return NULL;'),
        ('bool CvPlayer::canDoEvent(', 'return false;'),
        ('void CvPlayer::applyEvent(', 'return;'),
        ('void CvPlayer::trigger(const EventTriggeredData&', 'return;')]:
    body = method(signature).split('{', 1)[1].strip().splitlines()
    assert body[1].strip() == 'if (isInitializingSummon())' and body[2].strip() == expected
history = method('void CvPlayer::setTriggerFired(')
assert history.index('m_triggersFired.push_back') < history.index('isInitializingSummon()') < history.index('afterEventTriggered')

parts = {
    'guard': span(player, 'namespace\n{\n\t// Synchronous only.', '// advc.003u: Statics moved'),
    'activate': span(alive, 'if (!isInitializingSummon() &&', 'gDLL->openSlot'),
    'turn_entry': span(turn, 'if (bNewValue && isInitializingSummon()', 'changeGoldenAgeTurns('),
    'count': span(turn, 'kGame.changeNumGameTurnActive(1);', 'if (isAlive() && !isHuman()'),
    'turn': span(turn, 'if (kGame.getElapsedGameTurns() > 0 && isAlive())', '/*\tK-Mod. Call CvTeam'),
    'deactivate': span(turn, 'kGame.changeNumGameTurnActive(-1);', 'if (bDoTurn)'),
    'do_turn': entry('void CvPlayer::doTurn()', 'PROFILE_FUNC();'),
    'events': entry('void CvPlayer::doEvents()', 'if (GC.getGame().isOption('),
    'summon': span(apply, 'CvGame& kGame = GC.getGame();\n\t\t\tCvPlayerAI& kNewPlayer',
                   '\n\t\t}\n\t}\n\t// XANA:'),
}

cpp = (here / "driver.cpp.in").read_text()
for key, code in parts.items():
    token = '@' + key + '@'
    assert cpp.count(token) == 1
    cpp = cpp.replace(token, code)
with tempfile.TemporaryDirectory() as out:
    test = Path(out) / 'activation'
    subprocess.run(['g++', '-std=c++03', '-Wall', '-Wextra', '-pedantic', '-Werror',
                    '-no-pie', '-fsanitize=address,undefined', '-x', 'c++', '-', '-o', str(test)],
                   input=cpp, text=True, check=True)
    subprocess.run([str(test)], check=True, env=dict(os.environ,
                   ASAN_OPTIONS='detect_leaks=0', UBSAN_OPTIONS='halt_on_error=1'))
