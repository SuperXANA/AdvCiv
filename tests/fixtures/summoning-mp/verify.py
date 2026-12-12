#!/usr/bin/env python3
"""Compare the first two turns of Washington's MP fixture trace on both peers."""
from argparse import ArgumentParser
from pathlib import Path
import re

ROW = re.compile(r'SUMMON_MP (\w+) turn=(\d+) slot=(\d+) cities=(\d+) active=(\d+)')


def trace(path, expected_slot):
    rows = [(m[0],) + tuple(map(int, m[1:])) for m in
            ROW.findall(path.read_text(encoding='utf-8', errors='replace'))]
    if not rows:
        raise SystemExit('No SUMMON_MP records in %s' % path)
    _, turn, slot, _, _ = rows[0]
    if expected_slot is not None and slot != expected_slot:
        raise SystemExit('Expected slot %d in %s, got %d' % (expected_slot, path, slot))
    window = [row for row in rows if row[1] <= turn + 1]
    if (turn == 0 or window[:2] != [('aliveChange', turn, slot, 0, 0),
                                    ('acquired', turn, slot, 1, 0)] or
            [r[0] for r in window[2:]] != ['begin', 'events'] or
            any(t != turn + 1 or s != slot or n < 1 or active != 1
                for _, t, s, n, active in window[2:])):
        raise SystemExit('Unexpected activation sequence in %s\n%r' % (path, window))
    return window


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('host', type=Path)
    parser.add_argument('peer', type=Path)
    parser.add_argument('--slot', type=int)
    args = parser.parse_args()
    first = trace(args.host, args.slot)
    if trace(args.peer, args.slot) != first:
        raise SystemExit('The peer traces differ')
    print('Matching MP traces for slot %d starting on turn %d' % (first[0][2], first[0][1]))
