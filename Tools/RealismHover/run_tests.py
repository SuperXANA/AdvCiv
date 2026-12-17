"""Run with Python 3.8+ from any directory. Standard library only. No build."""
from dataclasses import replace
from fractions import Fraction
from itertools import product
import json
import re
import sys

from fixtures import (ATTITUDES, CONTEXTS, DESCRIPTIONS, HERE, HOVER, LANGS, PREFIX,
                      SLOT, TEXT, State, check, nearest, predict, show, tip)

CASES = json.loads((HERE / 'cases.json').read_text(encoding='utf-8'))
SEEN = {lang: set() for lang in LANGS}
TOTAL = 0


def exercise(s, expected=None, language='English'):
    global TOTAL
    txt, keys = show(s, language)
    if expected is not None:
        check(keys[3:] == expected.split(), (s, expected, keys, txt))
    check('TXT_KEY_' not in txt and not SLOT.search(txt), (s, txt))
    check(not re.search(r'[-+]\d+\s*:', txt), ('possible attitude bonus', txt))
    check(not txt or (keys[2] == 'STATUS' and txt.count('\n') == len(keys[3:]) -
          sum(k in DEEDS for k in keys[3:])), (keys, txt))
    SEEN[language].update(keys)
    TOTAL += 1
    return txt, keys


DEEDS = ('COOPERATION', 'FAITH_SHARED', 'FAITH_LOST', 'CIVIC_SHARED', 'CIVIC_LOST',
         'TRADE_EASED', 'TRADE_STRAINED', 'WAR_SHARED', 'WAR_ENDED')


def snapshots():
    for example in CASES:
        s = State(**example['state'])
        txt, keys = exercise(s)
        check(keys == example['keys'].split(), (example['title'], keys))
        check(txt == example['english'], (example['title'], 'English snapshot mismatch', txt))


def attitudes():
    # Independent lookup, with explicit clamped endpoints. Rows are stored -1, 0, +1.
    after = ((0, 0, 1, 2, 3), (0, 1, 2, 3, 4), (1, 2, 3, 4, 4))
    for base, team, shift, trust in product(range(5), range(5), (-1, 0, 1), (-50, 0, 50)):
        to = after[shift+1][base]
        team_to = after[shift+1][team]
        expected = ['STEADY'] if trust else []
        if base != to:
            expected.append('SHIFT' if trust else 'BOND_SHIFT')
        elif shift:
            expected.append('AT_LIMIT')
        if team != base and team != team_to:
            expected.append('EMBARGO')
        if trust:
            expected.append('AID_HIGHER' if trust > 0 else 'AID_LOWER')
        txt, _ = exercise(State(base=base, team=team, stored=shift, trust=trust,
                                target=trust), ' '.join(expected))
        if base != to:
            sep = ' becomes ' if trust else ' to '
            check(ATTITUDES[base]+sep+ATTITUDES[to]+'.' in txt, txt)
        elif shift:
            check('stays '+ATTITUDES[base]+'.' in txt, txt)
        if team != base and team != team_to:
            check('team attitude shifts from '+ATTITUDES[team]+' to '+ATTITUDES[team_to] in txt, txt)


def bonds():
    for bond, rapport, previous, raw in [
        (70, 0, 0, 1), (-70, 0, 0, -1), (70, 70, 0, 0), (-70, -70, 0, 0),
        (50, 0, 0, 1), (-50, 0, 0, -1), (47, 0, 0, 0), (30, 0, 1, 1),
        (28, 0, 1, 0), (-30, 0, -1, -1), (-30, 0, 1, 0), (30, 0, 0, 0)]:
        s = State(bond=bond, rapport=rapport, previous=previous)
        check(s.shift() == raw, s)
        exercise(s, 'BOND_SHIFT' if raw else '')
    # Guarded covers -9 through +9. Numerical adjustments still use the rounded value.
    for n in (-9, -1, 1, 9):
        txt, _ = exercise(State(trust=n, target=n),
                          'STEADY AID_HIGHER' if n > 0 else 'STEADY AID_LOWER')
        check('Guarded' in txt, txt)
    # Trust's sign and the direction of the category change can differ.
    exercise(State(trust=10, target=10, bond=-80), 'STEADY SHIFT AID_HIGHER')
    exercise(State(trust=-10, target=-10, bond=80), 'STEADY SHIFT AID_LOWER')


def history():
    good = (20, 16, 'REQUEST_FOR_AID_IN_WAR')
    bad = (-30, 1, 'WAR_DECLARATION')
    neg = predict(good, bad)
    pos = predict((60, 16, good[2]), (-10, 1, bad[2]))
    check(neg['target'] == -29 and neg['memory'] == 1, neg)
    check(pos['target'] == 29 and pos['memory'] == 16, pos)
    for trust, data, msg in [(38, neg, 'LOWER ADVERSE SHIFT AID_HIGHER'),
                             (-38, pos, 'HIGHER FAVORABLE SHIFT AID_LOWER'),
                             (0, neg, 'LOWER ADVERSE'), (0, pos, 'HIGHER FAVORABLE'),
                             (-60, neg, 'LESS_DISTRUST ADVERSE SHIFT AID_LOWER'),
                             (60, pos, 'LESS_TRUST FAVORABLE SHIFT AID_HIGHER')]:
        txt, _ = exercise(State(trust=trust, **data), msg)
        check(DESCRIPTIONS[data['memory']] in txt, txt)
    tie = predict(good, (-10, 1, bad[2]))
    check(tie == {'target': 0}, tie)
    exercise(State(**tie), '')
    exercise(State(trust=22, **tie), 'NEUTRAL AID_HIGHER')
    # Several weaker positives beat the single largest negative. Select on net side.
    mixed = predict(good, good, (-15, 1, bad[2]))
    check(mixed['target'] == 9 and mixed['memory'] == 16, mixed)
    exercise(State(**mixed), 'HIGHER FAVORABLE')
    # An exact tie in relevance on the winning side keeps the first record.
    check(predict(good, (20, 35, 'LIBERATED_CITY'))['memory'] == 16, 'oldest tie')
    # Approximate one Normal-speed inertia trajectory at factor 5 with fixed target.
    # Recompute the stored shift on the unrounded value and carry hysteresis forward.
    actual, previous = Fraction(50), 0
    trajectory = []
    for turn in range(10):
        displayed = nearest(actual)
        previous = tip(actual, 0, 0, previous)
        trajectory.append(displayed)
        state = State(trust=displayed, stored=previous, **neg)
        txt, keys = exercise(state)
        check('ADVERSE' in keys and 'LOWER' in keys, (turn, txt))
        check(('AID_HIGHER' in keys) == (displayed > 0), (turn, txt))
        check(('AID_LOWER' in keys) == (displayed < 0), (turn, txt))
        # At index 2 the previous shift persists inside the 12..19 band.
        check(('SHIFT' in keys) == (turn < 3), (turn, txt))
        actual += (neg['target'] - actual) / 5
    check(trajectory == [50, 34, 22, 11, 3, -3, -8, -12, -16, -18], trajectory)


def reasons():
    s = State(target=15, outcome=10, context='CIVIC_CHANGE')
    for alter in (dict(context='UNKNOWN'), dict(context=''), dict(memory=-2),
                  dict(memory=37), dict(memory=99), dict(outcome=0), dict(outcome=-1),
                  dict(memory=12, description='TXT_KEY_MISSING'), dict(memory=12, description='')):
        exercise(replace(s, **alter), 'HIGHER')
    exercise(replace(s, target=0), '')  # small nonzero evidence rounded to zero
    exercise(replace(s, target=0, trust=-2), 'NEUTRAL AID_LOWER')
    exercise(State(context='KEPT_AGREEMENTS', target=-2, outcome=-2), 'LOWER')
    # A typed request takes priority over its broader civic context.
    text = '"Ihr habt uns geholfen!"'
    txt, _ = exercise(replace(s, memory=12, description=text), 'HIGHER FAVORABLE', 'German')
    check(text in txt, txt)


def modes():
    s = State(trust=50, target=20, bond=50, rapport=-5, stored=1,
              context='KEPT_AGREEMENTS', outcome=22)
    for overrides in (dict(mode=0), dict(relevant=False), dict(initialized=False)):
        check(exercise(replace(s, debug=True, **overrides)) == ('', []), overrides)
    for opts in ({}, dict(us_vassal=True), dict(them_vassal=True), dict(war=True),
                 dict(team=1), dict(war=True, locked=True)):
        state = replace(s, mode=1, **opts)
        exercise(state, 'LESS_TRUST COOPERATION FAVORABLE RECORD_ONLY')
        txt, _ = exercise(replace(state, debug=True, count=19),
                          'LESS_TRUST COOPERATION FAVORABLE RECORD_ONLY DEBUG')
        check('Trust 50  Target 20  Bond 50  Rapport -5  Raw shift 0  All memories 19' in txt, txt)
    exercise(State(mode=1), 'RECORD_ONLY')
    s = State(trust=50, target=50, stored=1, base=2)
    exercise(replace(s, us_vassal=True, base=4), 'STEADY VASSAL')
    exercise(replace(s, them_vassal=True), 'STEADY VASSAL AID_HIGHER')
    exercise(replace(s, us_other=True), 'STEADY SHIFT')
    exercise(replace(s, them_other=True), 'STEADY SHIFT AID_HIGHER')
    exercise(replace(s, war=True), 'STEADY TALKS_SHORTER')
    exercise(State(war=True, trust=-50, target=-50), 'STEADY TALKS_LONGER')
    exercise(State(war=True, bond=70), '')
    for flag in ('us_other', 'them_other', 'human_team', 'always_war', 'locked'):
        exercise(replace(s, war=True, **{flag: True}), 'STEADY')
    exercise(replace(s, always_war=True), 'STEADY')
    # Integer examples at a threshold of 200 and baseline timer of 20.
    for t, limit, wait in ((-100, 100, 30), (-50, 150, 25), (0, 200, 20),
                           (50, 250, 15), (100, 300, 10)):
        check(200*(200+t)//200 == limit and nearest(Fraction(20*(200-t), 200)) == wait, t)
    check(30*201//200 == 30 and nearest(Fraction(10*199, 200)) == 10, 'rounding')


def languages():
    trust = 'ABSOLUTE_DISTRUST PARANOID DISTRUSTFUL SUSPICIOUS WARY GUARDED UNWARY RELIABLE CONFIDENT CREDIBLE ABSOLUTE_TRUST'
    bond = 'HATED RESENTED FRACTURED COLD DISTANT NEUTRAL LIKED WARM BEFRIENDED LOVED DEVOTED'
    for arr, prefix, names in [('aszTrust', 'TRUST_', trust), ('aszBond', 'BOND_', bond)]:
        check(HOVER.arrays[arr] == [PREFIX+prefix+n for n in names.split()], arr)
    # Test every integer band, separately checking the label indices rather than deriving
    # the expected labels with the formula under test.
    edges = [-82, -63, -45, -27, -9, 10, 28, 46, 64, 83]
    for lang in LANGS:
        for n in range(-100, 101):
            i = sum(n >= edge for edge in edges)
            state = State(trust=n, bond=-n, target=n, debug=True)
            txt, keys = exercise(state, language=lang)
            check(keys[:2] == ['TRUST_'+trust.split()[i], 'BOND_'+bond.split()[10-i]], (n, txt))
        for ctx, positive, negative in zip(CONTEXTS, DEEDS[0:2]+DEEDS[3::2], (None,)+DEEDS[2::2]):
            for sign, key in ((1, positive), (-1, negative)):
                if key is None:
                    continue
                exercise(State(context=ctx, outcome=sign*15, target=sign*13),
                         ('HIGHER '+key+' FAVORABLE' if sign > 0 else 'LOWER '+key+' ADVERSE'), lang)
        for state in (State(mode=1), State(us_vassal=True), State(trust=25, war=True),
                      State(trust=-25, war=True), State(bond=-70), State(trust=50, base=4, team=2),
                      State(trust=-45, target=-9), State(trust=45, target=9)):
            exercise(state, language=lang)
        check({PREFIX+k for k in SEEN[lang]} == set(TEXT), (lang, set(TEXT)-{PREFIX+k for k in SEEN[lang]}))


def main():
    for group in [snapshots, attitudes, bonds, history, reasons, modes, languages]:
        before = TOTAL
        group()
        print('PASS  %-12s %4d renders' % (group.__name__, TOTAL-before))
    print('PASS  %d offline renders, %d XML keys, %d languages' % (TOTAL, len(TEXT), len(LANGS)))
    if '--examples' in sys.argv:
        for row in CASES:
            print('\n%s on %s (%s)' % (row['observer'], row['subject'], row['title']))
            print(show(State(**row['state']))[0])


if __name__ == '__main__':
    main()
