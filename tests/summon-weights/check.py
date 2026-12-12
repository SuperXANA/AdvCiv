#!/usr/bin/env python3
"""Compile the live CvPlayer selectors with deterministic game metadata and RNG."""
import os
from pathlib import Path
import subprocess
import tempfile


def run(fixture):
    fixture = Path(fixture).resolve()
    here = Path(__file__).resolve().parent
    player = Path(os.environ.get('SUMMON_SOURCE', here.parents[1] / 'CvGameCoreDLL/CvPlayer.cpp'))
    source = player.read_text(encoding='utf-8')
    resolver = fixture.parent.name == 'summon-resolver'
    start = source.index('void buildEligibleSummonCandidates(' if resolver else 'bool addSummonWeight(')
    end_marker = '// End summon resolver' if resolver else '// Master resolver.'
    end = source.index(end_marker, start)
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        generated = '#line %d "CvPlayer.cpp"\n' % (source.count('\n', 0, start) + 1)
        (tmp / 'summon_impl.h').write_text(generated + source[start:end])
        command = ['g++', '-std=c++03', '-Wall', '-Wextra', '-Werror', '-pedantic',
                   '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-no-pie',
                   '-I', str(here), '-I', str(tmp), str(fixture), '-o', str(tmp / 'check')]
        subprocess.run(command, check=True)
        subprocess.run([str(tmp / 'check')], check=True, env=dict(
            os.environ, ASAN_OPTIONS='detect_leaks=0:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    run(Path(__file__).with_suffix('.cpp'))
