"""Extract the Hated overlay's player codecs and unchanged baseline game repair.

The byte stream and cities are stand-ins. The compact map member declarations,
read/write slices, version assignments, and post-load repair come from C++.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BEFORE = '20d0dae725ac7501541808bab3acd642d6d4e9bb'
BASE = '5970334b64a875b5cdb370c94fc9a98db4eacda6'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--expect-original', action='store_true')
args = parser.parse_args()


def git(*argv):
    return subprocess.check_output(['git', '-C', str(ROOT), *argv]).decode('latin1')


def read(name):
    path = 'CvGameCoreDLL/' + name
    if args.expect_original:
        return git('show', BEFORE + ':' + path)
    return (ROOT / path).read_text(encoding='latin1')


def section(text, start, end, after=0):
    first = text.index(start, after)
    return text[first:text.index(end, first)]


def writer_prefix(text, cls):
    return section(text, 'uint uiFlag;', '\n\tpStream->Write(uiFlag);',
                   text.index('void ' + cls + '::write(')) + '\n\tpStream->Write(uiFlag);'


cv_player = read('CvPlayer.cpp')
header = read('CvPlayer.h')
cv_game = read('CvGame.cpp')
game_post_load = section(cv_game, 'void CvGame::onAllGameDataRead()', '\t// <advc.134a>',
                         cv_game.index('void CvGame::onAllGameDataRead()'))
migration = re.search(r'\tif \(m_uiSaveFlag < 28\)\n.*\Z', game_post_load, re.S)
members = re.findall(r'^[\t ]*ArrayEnumMap<(?:Religion|Corporation)Types,int,\w+> m_aiHas(?:Religion|Corporation)Count;', header, re.M)
assert len(members) == 2
begin = cv_player.index('\t\tm_aiNoCivicUpkeepCount.read(pStream);') + len('\t\tm_aiNoCivicUpkeepCount.read(pStream);')
reader = section(cv_player, '\n', '\t\tif (uiFlag >= 21)', begin)
writer = section(cv_player, '\tm_aiHasReligionCount.write(pStream);',
                 '\tm_abResearchingTech.write(pStream);')
fixture = Path(__file__).with_name('check.cpp').read_text()
for key, value in {
    'PLAYER_MEMBERS': '\n'.join(members),
    'PLAYER_READER': reader,
    'PLAYER_WRITER': writer_prefix(cv_player, 'CvPlayer') + '\n' + writer,
    'GAME_WRITER': writer_prefix(cv_game, 'CvGame'),
    'GAME_MIGRATION': migration.group(0) if migration else '',
    'TEST_ORIGINAL': 'true' if args.expect_original else 'false',
}.items():
    fixture = fixture.replace('@' + key + '@', value)
assert not re.search(r'@[A-Z_]+@', fixture)

# XANA: 12-07-2026 Scope the count regression to its codec inputs (ChatGPT)
# The extracted codecs use CvPlayer and CvGame. CvPlayerAI.cpp has its own tests.
assert cv_game == git('show', BASE + ':CvGameCoreDLL/CvGame.cpp')
# XANA: 12-07-2026 Scope the count regression to its codec inputs (ChatGPT)

if not args.expect_original:
    # Match the baseline segments and prove the prior XANA lines are preserved.
    for name, src in [('CvPlayer.cpp', cv_player), ('CvPlayer.h', header), ('CvGame.cpp', cv_game)]:
        old = git('show', BEFORE + ':CvGameCoreDLL/' + name)
        # XANA: 12-07-2026 Allow new XANA restoration markers in the codec fixture (ChatGPT)
        prior_markers = [line for line in old.splitlines() if 'XANA:' in line]
        current_markers = iter(line for line in src.splitlines() if 'XANA:' in line)
        for prior_marker in prior_markers:
            assert prior_marker in current_markers, (name, prior_marker)
        # XANA: 12-07-2026 Allow new XANA restoration markers in the codec fixture (ChatGPT)
    base_player = git('show', BASE + ':CvGameCoreDLL/CvPlayer.cpp')
    base_game = git('show', BASE + ':CvGameCoreDLL/CvGame.cpp')
    base_repair = section(base_game, '\tif (m_uiSaveFlag < 28)',
                          '\t// <advc.134a>', base_game.index('void CvGame::onAllGameDataRead()'))
    assert migration and migration.group(0) == base_repair
    assert reader in base_player and writer in base_player
    base_header = git('show', BASE + ':CvGameCoreDLL/CvPlayer.h')
    assert all(line in base_header for line in members)
    assert writer_prefix(cv_player, 'CvPlayer') == writer_prefix(base_player, 'CvPlayer')
    assert writer_prefix(cv_game, 'CvGame') == writer_prefix(base_game, 'CvGame')

with tempfile.TemporaryDirectory(prefix='hated-baseline-counts-') as temp:
    directory = Path(temp)
    cpp, binary = directory / 'check.cpp', directory / 'check'
    cpp.write_text(fixture)
    flags = ['-std=c++03', '-Wall', '-Wextra', '-Werror', '-pedantic', '-fno-exceptions',
             '-fsigned-char', '-fsanitize=address,undefined', '-fno-pie', '-no-pie']
    subprocess.run([os.getenv('CXX', 'g++'), *flags, str(cpp), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True, env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0',
                   UBSAN_OPTIONS='halt_on_error=1'))
