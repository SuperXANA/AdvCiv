#!/usr/bin/env python3
"""Check event XML structure and the opt-in fixture without loading Civilization IV."""
from pathlib import Path
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
XML = HERE.parents[2] / 'Assets' / 'XML'
EVENTS = XML / 'Events'


def parse(path):
    root = ET.parse(path).getroot()
    for element in root.iter():
        element.tag = element.tag.split('}')[-1]
    return root


schema = parse(EVENTS / 'CIV4EventSchema.xml')
definitions = {element.get('name'): element for element in schema}
assert len(definitions) == len(schema), 'Duplicate XDR element name'
assert all(e.get('type') in definitions for e in schema.iter('element'))


def check_structure(node):
    # This schema uses ordered, nonrecursive element lists.
    index = 0
    for child in definitions[node.tag]:
        maximum = child.get('maxOccurs', '1')
        count = 0
        while index < len(node) and node[index].tag == child.get('type'):
            check_structure(node[index])
            count += 1
            index += 1
        assert count >= int(child.get('minOccurs', '1')), (node.tag, child.get('type'))
        assert maximum == '*' or count <= int(maximum), (node.tag, child.get('type'))
    assert index == len(node), (node.tag, node[index].tag)


def records(directory, kind):
    tree = parse(directory / ('CIV4' + kind + 's.xml'))
    check_structure(tree)
    entries = tree.findall('./' + kind + 's/' + kind)
    by_id = {e.findtext('Type'): e for e in entries}
    assert entries and len(by_id) == len(entries)
    return by_id


events = records(HERE, 'EventInfo')
triggers = records(HERE, 'EventTriggerInfo')
live_events = records(EVENTS, 'EventInfo')
live_triggers = records(EVENTS, 'EventTriggerInfo')
assert events.keys().isdisjoint(live_events)
assert triggers.keys().isdisjoint(live_triggers)
trigger = triggers['EVENTTRIGGER_SUMMON_TEST']
assert trigger.findtext('iWeight') == '0' and trigger.findtext('bPickPlayer') == '0'
assert trigger.findtext('bPickCity') == '1'
assert {e.text for e in trigger.findall('Events/Event')} == events.keys()

civs = parse(XML / 'Civilizations' / 'CIV4CivilizationInfos.xml')
leaders = parse(XML / 'Civilizations' / 'CIV4LeaderHeadInfos.xml')
leader_ids = {e.findtext('Type') for e in leaders.iter('LeaderHeadInfo')}
pairs = {(e.findtext('Type'), entry.findtext('LeaderName'))
         for e in civs.iter('CivilizationInfo') if e.findtext('bAIPlayable') == '1'
         for entry in e.findall('Leaders/Leader') if entry.findtext('bLeaderAvailability') == '1'}
explicit = events['EVENT_SUMMON_TEST_EXPLICIT']
assert (explicit.findtext('SummonCivilizationToGame'), explicit.findtext('SummonLeaderToGame')) in pairs
weighted = events['EVENT_SUMMON_TEST_WEIGHTED']
leader_weights = {e.findtext('LeaderType'): int(e.findtext('iWeight'))
                  for e in weighted.findall('SummonLeaderToGameWeights/SummonLeaderToGameWeight')}
civ_weights = {e.findtext('CivilizationType'): int(e.findtext('iWeight'))
               for e in weighted.findall('SummonCivilizationToGameWeights/SummonCivilizationToGameWeight')}
assert leader_weights == {'LEADER_WASHINGTON': 2, 'LEADER_ELIZABETH': 3}
assert leader_weights.keys() <= leader_ids
assert civ_weights == {'CIVILIZATION_AMERICA': 1, 'CIVILIZATION_ENGLAND': 1}
assert all(any((civ, leader) in pairs for civ in civ_weights) for leader in leader_weights)

keys = {e.findtext('Tag') for e in parse(HERE / 'CIV4GameText_SummoningTest.xml')}
assert trigger.findtext('TriggerTexts/TriggerText/Text') in keys
assert all(e.findtext('Description') in keys and e.findtext('bPickCity') == '1'
           for e in events.values())
messages = {e.findtext('Tag'): e.findtext('English')
            for e in parse(XML / 'Text' / 'CIV4GameText_Summoning.xml')}
for suffix, count in [('', 3), ('_TWO', 4)]:
    message = messages['TXT_KEY_MISC_MOD_CITY_SPLIT' + suffix]
    assert all('%s' + str(i) + '_' in message for i in range(1, count + 1))
assert '%d1_' in messages['TXT_KEY_CITIES_REQUIRED_FOR_SUMMONING']
print('PASS: %d live events and %d live triggers, %d test events and %d test triggers'
      % (len(live_events), len(live_triggers), len(events), len(triggers)))
