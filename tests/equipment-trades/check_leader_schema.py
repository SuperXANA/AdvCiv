"""Check the portion of the Civ4 XDR grammar touched by the equipment tags.

This is a source check, not a Microsoft XML parser or Civ4 load test.
"""
import argparse
from copy import deepcopy
from pathlib import Path
import xml.etree.ElementTree as ET

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('baseline_leaders', type=Path, help='CIV4LeaderHeadInfos.xml from the pinned 1.14 commit')
args = parser.parse_args()
HERE = Path(__file__).resolve().parents[2]
SCHEMA = HERE / 'Assets/XML/Civilizations/CIV4CivilizationsSchema.xml'
XDR = '{urn:schemas-microsoft-com:xml-data}'
DT = '{urn:schemas-microsoft-com:datatypes}'
CIV4 = '{x-schema:CIV4CivilizationsSchema.xml}'
settings = [
    ('EquipmentRefuseAttitudeThreshold', 'ATTITUDE_CAUTIOUS'),
    ('EquipmentSingleCopyRefuseAttitudeThreshold', 'NO_ATTITUDE'),
    ('EquipmentMultipleCopiesRefuseAttitudeThreshold', 'ATTITUDE_PLEASED'),
    ('iEquipmentTradeReserve', '2'),
    ('iEquipmentTradeSupplyPreference', '-20'),
]
tags = [tag for tag, _ in settings]
root = ET.parse(SCHEMA).getroot()
types = {x.attrib['name']: x for x in root.findall(XDR+'ElementType')}
leader_rules = types['LeaderHeadInfo'].findall(XDR+'element')
rule_tags = [x.attrib['type'] for x in leader_rules]
start = rule_tags.index('StrategicBonusRefuseAttitudeThreshold') + 1
assert rule_tags[start:start + len(tags)] == tags
for index, (tag, value) in enumerate(settings):
    assert leader_rules[start + index].attrib == {'type': tag, 'minOccurs': '0'}
    assert types[tag].attrib['content'] == 'textOnly'
    if tag.startswith('i'):
        assert types[tag].attrib[DT + 'type'] == 'int'
        assert str(int(value)) == value

def match(entry):
    i = 0
    for rule in leader_rules:
        count = 0
        tag = CIV4 + rule.attrib['type']
        maximum = rule.attrib.get('maxOccurs', '1')
        while i < len(entry) and entry[i].tag == tag:
            i, count = i + 1, count + 1
        if count < int(rule.attrib.get('minOccurs', '1')):
            return False, f'missing {tag}; next {entry[i].tag if i < len(entry) else None}'
        if maximum != '*' and count > int(maximum):
            return False, f'too many {tag}'
    return i == len(entry), tuple(x.tag for x in entry[i:])

entries = ET.parse(args.baseline_leaders).getroot().findall('.//' + CIV4 + 'LeaderHeadInfo')
assert entries
for leader in entries:
    assert not any(leader.find(CIV4 + tag) is not None for tag in tags)
    leader_type = leader.findtext(CIV4 + 'Type')
    assert match(leader)[0], (leader_type, match(leader))
    for bitmask in range(1 << len(settings)):
        prototype = deepcopy(leader)
        insert = [e.tag for e in prototype].index(CIV4 + 'StrategicBonusRefuseAttitudeThreshold') + 1
        for i, (tag, value) in enumerate(settings):
            if bitmask & (1 << i):
                node = ET.Element(CIV4 + tag)
                node.text = value
                prototype.insert(insert, node)
                insert += 1
        assert match(prototype)[0], (leader_type, bitmask, match(prototype))
    prototype.insert(insert, deepcopy(prototype[insert - 1]))
    assert not match(prototype)[0], leader_type
    prototype.remove(prototype[insert])
    prototype[insert - 1], prototype[insert - 2] = prototype[insert - 2], prototype[insert - 1]
    assert not match(prototype)[0], leader_type
print(f'{len(entries)} unchanged pinned 1.14 leader records and {len(entries) * (1 << len(settings))} optional tag subsets match direct XDR element order/cardinality; duplicate/reordered tags rejected.')
