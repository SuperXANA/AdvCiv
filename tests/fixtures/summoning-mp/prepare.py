#!/usr/bin/env python3
"""Build an opt-in AdvCiv MP overlay. With no output argument, test it in a temp directory."""
from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
COMMON = HERE.parent / 'summoning'
ASSETS = HERE.parents[2] / 'Assets'
# Reuse the single-player fixture's schema and pair validation.
checked = run_path(str(COMMON / 'check.py'))
records = checked['records']

# The appended runtime snippets must remain compatible with Civ IV Python 2.4.
LOG = '''
def logSummonMP(phase, slot):
    player = gc.getPlayer(slot)
    if player.getLeaderType() == gc.getInfoTypeForString("LEADER_WASHINGTON"):
        CvUtil.pyPrint("SUMMON_MP %s turn=%d slot=%d cities=%d active=%d" %
            (phase, gc.getGame().getGameTurn(), slot, player.getNumCities(), int(player.isTurnActive())))
'''
PROBE = '''
def canTriggerSummonMPProbe(argsList):
    logSummonMP("events", argsList[0].ePlayer)
    return 0
'''


def inject(directory, kind, entries):
    name = 'CIV4' + kind + 's.xml'
    original = (ASSETS / 'XML' / 'Events' / name).read_bytes()
    end = ('</' + kind + 's>').encode('ascii')
    assert original.count(end) == 1
    added = b''.join(ET.tostring(e, encoding='us-ascii') for e in entries)
    (directory / name).write_bytes(original.replace(end, added + end))
    return records(directory, kind)


def build(output):
    assets = output / 'Assets'
    events = assets / 'XML' / 'Events'
    texts = assets / 'XML' / 'Text'
    python = assets / 'Python'
    for folder in (events, texts, python / 'EntryPoints'):
        folder.mkdir(parents=True, exist_ok=False)

    explicit = checked['events']['EVENT_SUMMON_TEST_EXPLICIT']
    installed = inject(events, 'EventInfo', [explicit])
    assert len(installed) == len(checked['live_events']) + 1
    text = 'CIV4GameText_SummoningTest.xml'
    (texts / text).write_bytes((COMMON / text).read_bytes())

    # A forced trigger goes through doEvents on every peer, even before the
    # normal weighted event delay. Only Julius Caesar can start the summon.
    summon = deepcopy(checked['trigger'])
    summon.find('Type').text = 'EVENTTRIGGER_SUMMON_MP'
    summon.find('bSinglePlayer').text = '0'
    summon.find('iWeight').text = '-1'
    summon.find('bRecurring').text = '0'
    summon.find('Events').remove(summon.find('Events')[1])
    index = list(summon).index(summon.find('bSummonLeaderToGame'))
    leader = ET.Element('PrereqLeader')
    leader.text = 'LEADER_JULIUS_CAESAR'
    assert leader.text in checked['leader_ids']
    summon.insert(index, leader)

    # A second forced trigger can run even with zero cities. The Python
    # predicate always vetoes it, so it only records entry into doEvents.
    probe = deepcopy(summon)
    probe.find('Type').text = 'EVENTTRIGGER_SUMMON_MP_PROBE'
    probe.find('bRecurring').text = '1'
    probe.find('bPickCity').text = '0'
    probe.find('PrereqLeader').text = 'LEADER_WASHINGTON'
    probe.find('Events/Event').text = 'EVENT_HEALING_PLANT_1'
    probe.find('PythonCanDo').text = 'canTriggerSummonMPProbe'
    for field in ('bSummonLeaderToGame', 'bSummonCivilizationToGame'):
        probe.remove(probe.find(field))
    triggers = inject(events, 'EventTriggerInfo', [summon, probe])
    assert len(triggers) == len(checked['live_triggers']) + 2
    for entry in (summon, probe):
        row = triggers[entry.findtext('Type')]
        assert row.findtext('iWeight') == '-1' and row.findtext('bSinglePlayer') == '0'
        assert len(row.find('Events')) == 1 and row.findtext('Events/Event') in installed
    assert summon.findtext('Events/Event') == explicit.findtext('Type')

    manager = (ASSETS / 'Python' / 'CvEventManager.py').read_bytes()
    for handler, phase, index in [('onSetPlayerAlive', 'aliveChange', 0),
                                  ('onCityAcquired', 'acquired', 1),
                                  ('onBeginPlayerTurn', 'begin', 1)]:
        signature = ('def %s(self, argsList):' % handler).encode('ascii')
        assert manager.count(signature) == 1
        hook = ('\n\t\tlogSummonMP("%s", argsList[%d])' % (phase, index)).encode('ascii')
        manager = manager.replace(signature, signature + hook)
    (python / 'CvEventManager.py').write_bytes(manager + LOG.encode('ascii'))
    interface = Path('EntryPoints') / 'CvRandomEventInterface.py'
    src = (ASSETS / 'Python' / interface).read_bytes()
    (python / interface).write_bytes(src + (LOG + PROBE).encode('ascii'))
    print('Validated MP overlay with one event, two triggers and four logging hooks.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('output', nargs='?', type=Path, help='new overlay directory')
    args = parser.parse_args()
    if args.output:
        args.output.mkdir(exist_ok=False)
        build(args.output)
    else:
        with TemporaryDirectory() as tmp:
            build(Path(tmp))
