#!/usr/bin/env python3
"""Exercise exact restored baseline team selection, alliance, and resource UI code."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


BASE = '5970334b64a875b5cdb370c94fc9a98db4eacda6'
PRIOR = '1d0d20858aa6588d294d5310a721e1356587dcc3'
# XANA: 12-07-2026 Verify the historical transfer and the current target functions (ChatGPT)
RECONCILED = '9db9cf5fca7cf8877673b066f8241cf1a76cf1d2'
# XANA: 12-07-2026 Verify the historical transfer and the current target functions (ChatGPT)
HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--expect-original', action='store_true')
args = parser.parse_args()


def git_source(sha, path):
    return subprocess.check_output(['git', '-C', str(ROOT), 'show', f'{sha}:{path}'])


def function(source, signature):
    start = source.index(signature)
    opening = source.index(b'{', start + len(signature))
    depth = 1
    for pos in range(opening + 1, len(source)):
        depth += (source[pos] == ord('{')) - (source[pos] == ord('}'))
        if depth == 0:
            return source[start:pos + 1]
    raise AssertionError(signature)


specs = {
    'CvGameCoreDLL/CvTeam.cpp': [
        b'void CvTeam::addTeam(', b'void CvTeam::shareCounters(',
        b'void CvTeam::updateLeaderID()', b'PlayerTypes CvTeam::getRandomMemberAlive(',
    ],
    'CvGameCoreDLL/CvCity.cpp': [b'void CvCity::changeNumBonuses('],
}
selected = []
for path, signatures in specs.items():
    old = git_source(PRIOR, path)
    baseline = git_source(BASE, path)
    current = (ROOT / path).read_bytes()
    predicted = old
    for sig in signatures:
        previous_f = function(old, sig)
        baseline_f = function(baseline, sig)
        assert b'XANA:' not in previous_f and b'XANA:' not in baseline_f
        assert predicted.count(previous_f) == 1
        predicted = predicted.replace(previous_f, baseline_f, 1)
        # XANA: 12-07-2026 Verify the historical transfer and the current target functions (ChatGPT)
        checked_f = previous_f if args.expect_original else function(current, sig)
        if not args.expect_original:
            assert checked_f == baseline_f, f'Baseline function changed in {path}: {sig!r}'
        selected.append(checked_f)
    if not args.expect_original:
        assert git_source(RECONCILED, path) == predicted, f'Historical transfer differs in {path}'
    # XANA: 12-07-2026 Verify the historical transfer and the current target functions (ChatGPT)


def marker(source, start, end):
    if start not in source:
        assert args.expect_original
        return b''
    at = source.index(start)
    return source[at:source.index(end, at) + len(end)]


replacements = {
    b'@OPEN_BORDERS@': marker(selected[0], b'kOther.AI_setOpenBordersCounter(getID()', b'/ getNumMembers());'),
    b'@SHARED_WAR@': marker(selected[1], b'if (kShareTeam.AI_getSharedWarSuccess', b'kShareTeam.AI_getSharedWarSuccess(eLoopTeam));'),
    b'@UPDATE_LEADER@': selected[2],
    b'@RANDOM_MEMBER@': selected[3],
    b'@CHANGE_BONUS@': selected[4],
    b'@ORIGINAL@': b'true' if args.expect_original else b'false',
}
source = HERE.with_name('check.cpp').read_bytes()
for pattern, replacement in replacements.items():
    assert source.count(pattern) == 1
    source = source.replace(pattern, replacement)
with tempfile.TemporaryDirectory() as tmp:
    inp = Path(tmp) / 'checks.cpp'
    exe = Path(tmp) / 'checks'
    inp.write_bytes(source)
    subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++03', '-fno-exceptions',
                    '-Wall', '-Wextra', '-Werror', '-pedantic', '-no-pie', '-fno-pie',
                    '-fsanitize=address,undefined', str(inp), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
