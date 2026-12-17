"""Regression checks for sim --timing. The simulator supplies all game math."""
import csv
from collections import defaultdict
from pathlib import Path
import subprocess

def require(test, message):
    if not test:
        raise SystemExit("timing failure: " + message)

def check(csv_text):
    groups = defaultdict(lambda: defaultdict(list))
    for row in csv.DictReader(csv_text.splitlines()):
        groups[row.pop('observer')][row.pop('scenario')].append(
            {k: float(v) for k, v in row.items() if k != 'action'})
    require(set(groups) == {'Aqasha', 'Nerath', 'Rusa Imperio'}, "observer roster")
    for name, cases in groups.items():
        def expect(case, key, *values):
            measured = [r[key] for r in cases[case]]
            require(len(measured) == len(values) and
                    all(y is None or abs(x-y) < .001 for x,y in zip(measured, values)),
                    '%s %s %s: got %s, expected %s' % (name, case, key, measured, values))

        require(len(cases) == 24, name + ' case count')
        for case, rows in cases.items():
            for row in rows:
                require(abs(row['delta'] - row['immediate'] - row['convergence']) < .00002,
                        name + ' ' + case + ' trust accounting')
        rusa = name == 'Rusa Imperio'
        expect('control', 'surprise', 1.39990, .89990, 0)
        expect('control', 'raw_outcome', -34.99756, -22.49756, 0)
        expect('control', 'immediate', -27.99121, 0, 0)
        expect('control', 'convergence', 0, 0, -12.00146)
        expect('ties', 'stakes', 0, 1.5)
        expect('derived', 'immediate', -28.70898, 0)
        expect('control', 'outcome', -35, -22, 0)
        expect('control', 'delta', -27.99121, 0, None)
        expect('control', 'target', -41, -52, -52)
        expect('war', 'delta', -79.98047, None)
        expect('war', 'outcome', -100, 0)
        expect('war', 'attitude_after', 13, -4)
        expect('secondary', 'attitude_after', 14)
        expect('secondary', 'delta', -56.93164)
        expect('enemy', 'delta', 0)
        expect('enemy', 'outcome', -69)
        expect('war_raze', 'delta', -79.98047, 0, 0, None, None)
        expect('war_raze', 'records', 1, 2, 3, 3, 3)
        expect('war_raze', 'outcome', -100, -58, -42, 0, 0)
        expect('war_raze', 'half_life', 150, 75, 150, 0, 0)
        require(cases['war_raze'][3]['target'] < cases['war'][1]['target']
                and cases['war_raze'][-1]['trust_after'] < -70, name + ' continuing harm')
        expect('holy_pair', 'outcome', -90, -68)
        expect('holy_pair', 'delta', -71.77246, 0)
        expect('one_event', 'records', 1, 2, 2)
        expect('one_event', 'delta', -28.70898, 0, None)
        expect('independent', 'outcome', -36, -71 if rusa else -35, 0)
        expect('independent', 'delta', -28.70898, -24.17578 if rusa else 0, None)
        expect('independent', 'half_life', 40, 100, 0)
        expect('reverse', 'delta', -57.41797 if rusa else -28.70898, 0)
        expect('ties', 'added', 0, 1)
        expect('ties', 'deed_ties', 0, 1)
        expect('ties', 'delta', 0, -29.98047)
        expect('custom', 'delta', -28.70898, -46.29102)
        expect('first', 'attitude_after', -1, -4, -4)
        expect('first', 'deed_rapport', .10010, -.04980, 0)
        expect('first', 'delta', -8.05762, 0, None)
        expect('first', 'bond', 0, 0, -20)
        for case in ('cold', 'known'):
            expect(case, 'delta', -8.05762)
            expect(case, 'outcome', -80)
        expect('neutral', 'delta', 0)
        expect('neutral', 'outcome', -76)
        expect('first_help', 'outcome', 26)
        expect('first_help', 'deed_rapport', 0)
        expect('saturated', 'delta', -100, 0)
        expect('unmet_guard', 'records', 0)
        expect('boundary', 'turn', 42, 42, 42)
        expect('boundary', 'delta', -28.70898, -10.47021, -26.44238)
        expect('fallen', 'delta', -28.70898, None, 0)
        expect('no_update', 'turn', 41, 42)
        expect('no_update', 'delta', -28.70898, 0)
        expect('derived', 'added', 1, 2)
        expect('derived', 'delta', -28.70898, -13.18457 if rusa else -13.47021)
        expect('subjects', 'delta', -28.70898, -28.70898, 0, 0)
        expect('reset', 'delta', -28.70898, -28.70898)
        print("%s: %d timing cases passed" % (name, len(cases)))

if __name__ == '__main__':
    check(subprocess.check_output([str(Path(__file__).resolve().with_name('sim')), '--timing'],
                                  universal_newlines=True))
