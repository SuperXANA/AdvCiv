#!/usr/bin/env python3
"""Make a disposable single-player overlay for testing the slot selected by a summon."""
from argparse import ArgumentParser
from pathlib import Path
from runpy import run_path
from shutil import copyfile
from tempfile import TemporaryDirectory

here = Path(__file__).resolve().parent
fixture = run_path(str(here / 'check.py'))


def prepare(root):
    events = root / 'Assets' / 'XML' / 'Events'
    events.mkdir(parents=True)
    for kind, ids in [('EventInfo', 'events'), ('EventTriggerInfo', 'triggers')]:
        filename = 'CIV4' + kind + 's.xml'
        base = (fixture['EVENTS'] / filename).read_bytes()
        extras = (here / filename).read_bytes()
        opening = ('<' + kind + 's>').encode('ascii')
        closing = ('</' + kind + 's>').encode('ascii')
        assert base.count(closing) == extras.count(closing) == extras.count(opening) == 1
        records = extras.split(opening)[1].split(closing)[0]
        (events / filename).write_bytes(base.replace(closing, records + closing))
        installed = fixture['records'](events, kind)
        assert set(installed) == set(fixture['live_' + ids]) | set(fixture[ids])
    text = events.parent / 'Text'
    text.mkdir()
    name = 'CIV4GameText_SummoningTest.xml'
    copyfile(here / name, text / name)
    print('Validated single-player overlay with two choices and a zero-weight trigger.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('output', nargs='?', type=Path, help='New directory. Omit for a temporary validation run.')
    args = parser.parse_args()
    if args.output is None:
        with TemporaryDirectory() as temp:
            prepare(Path(temp))
    else:
        args.output.mkdir(parents=True)
        prepare(args.output)
