#!/usr/bin/env python3
"""Check actual UWAI installation paths, XDR declarations and registration order.

This is source/XML structural validation, not execution of Civ4's XML parser.
"""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[2]
loader = (root / 'CvGameCoreDLL/CvXMLLoadUtilitySet.cpp').read_text()

# XANA: 12-08-2026 Check the installed UWAI leader roster
def load_call(info):
    pattern = rf'LoadGlobalClassInfo\(GC\.{info},\s*"([^"]+)",\s*"([^"]+)",\s*"([^"]+)"'
    calls = list(re.finditer(pattern, loader))
    assert len(calls) == 1, info
    return calls[0]


call = load_call('m_paWarUtilityAspectAIInfo')
# XANA: 12-08-2026 Check the installed UWAI leader roster
file_root, directory, xpath = call.groups()
leader = loader.index('LoadGlobalClassInfo(GC.m_paLeaderHeadInfo,')
assert call.start() < leader, 'Aspect type IDs/count must exist before leader XML/cache reads'
path = root / 'Assets/XML' / directory / (file_root + '.xml')
assert path.is_file(), 'Aspect XML must exist at the actual loader path'
document = ET.parse(path).getroot()
namespace = document.tag.split('}')[0][1:]
assert namespace.startswith('x-schema:')
schema_path = path.parent / namespace[len('x-schema:'):]
schema = ET.parse(schema_path).getroot()
xdr = {'x': 'urn:schemas-microsoft-com:xml-data'}
declarations = {e.attrib['name']: e for e in schema.findall('x:ElementType', xdr)}
parts = xpath.split('/')
assert document.tag.split('}')[-1] == parts[0]
for parent, child in zip(parts, parts[1:]):
    declaration = declarations[parent]
    assert child in [e.attrib['type'] for e in declaration.findall('x:element', xdr)]
for key in ['Type', 'Description', 'iAIWeight']:
    assert key in declarations
    assert key in [e.attrib['type'] for e in declarations[parts[-1]].findall('x:element', xdr)]
rows = document.findall('.//{%s}%s' % (namespace, parts[-1]))
types = [row.find('{%s}Type' % namespace).text for row in rows]
assert len(types) == 29 and len(set(types)) == 29
for row in rows:
    assert int(row.find('{%s}iAIWeight' % namespace).text) == 100
    assert row.find('{%s}Description' % namespace).text
aspect = (root / 'CvGameCoreDLL/WarUtilityAspect.h').read_text()
keys = re.findall(r'getInfoTypeForString\("(WARUTILITYASPECTAI_[^"]+)"\)', aspect)
assert len(keys) == 29 and set(keys) == set(types)
assert not (root / 'Assets/XML/GameInfos/CIV4WarUtilityAspectAIInfos.xml').exists()
print('PASS: actual loader path/order, colocated XDR schema and all 29 aspect keys/defaults')

# XANA: 12-08-2026 Check the installed UWAI leader roster
leader_root, leader_dir, leader_xpath = load_call('m_paLeaderHeadInfo').groups()
civ_root, civ_dir, civ_xpath = load_call('m_paCivilizationInfo').groups()
leader_path = root / 'Assets/XML' / leader_dir / (leader_root + '.xml')
civ_path = root / 'Assets/XML' / civ_dir / (civ_root + '.xml')

leader_doc = ET.parse(leader_path).getroot()
leader_records = './/' + '/'.join('{*}' + tag for tag in leader_xpath.split('/')[1:])
leader_types = [row.findtext('{*}Type') for row in leader_doc.findall(leader_records)]
assert leader_types and None not in leader_types
assert len(leader_types) == len(set(leader_types))

civ_doc = ET.parse(civ_path).getroot()
civ_records = './/' + '/'.join('{*}' + tag for tag in civ_xpath.split('/')[1:])
referenced_types = {
    row.findtext('{*}LeaderName')
    for civ in civ_doc.findall(civ_records)
    for row in civ.findall('{*}Leaders/{*}Leader')
}
assert referenced_types and None not in referenced_types
missing = referenced_types.difference(leader_types)
assert not missing, f'{len(missing)} missing installed leaders: {", ".join(sorted(missing))}'
print(f'PASS: {len(leader_types)} installed leaders resolve all {len(referenced_types)} civilization references')
# XANA: 12-08-2026 Check the installed UWAI leader roster
