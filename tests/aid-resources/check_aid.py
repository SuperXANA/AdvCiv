#!/usr/bin/env python3
"""Check XDR wiring, then run both extracted plea decisions with a host C++03 compiler."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DLL = ROOT / 'CvGameCoreDLL'
TAGS = ('iPleaGrantChancePercent', 'iAcceptPleaRequestProb')


def source(name):
    code = (DLL / name).read_text(encoding='latin1')
    return re.sub(r'/\*[\s\S]*?\*/|//[^\n]*', '', code)


def body(code, signature):
    start = code.index(signature)
    depth = 0
    for pos in range(code.index('{', start), len(code)):
        depth += (code[pos] == '{') - (code[pos] == '}')
        if depth == 0:
            return code[start:pos + 1]
    raise ValueError('Unterminated block: ' + signature)


def fixture():
    schema = ET.parse(ROOT / 'Assets/XML/Civilizations/CIV4CivilizationsSchema.xml')
    leader = schema.find("{*}ElementType[@name='LeaderHeadInfo']")
    for tag in TAGS:
        definition, = schema.findall("{*}ElementType[@name='%s']" % tag)
        assert definition.get('{urn:schemas-microsoft-com:datatypes}type') == 'int', tag
        rule, = leader.findall("{*}element[@type='%s']" % tag)
        assert (rule.get('minOccurs'), rule.get('maxOccurs', '1')) == ('0', '1'), tag

    header = source('CvInfo_Civilization.h')
    info = source('CvInfo_Civilization.cpp')
    reader = body(info, 'bool CvLeaderHeadInfo::read(CvXMLLoadUtility')
    constructor = info.split('CvLeaderHeadInfo::CvLeaderHeadInfo()', 1)[1].split('{', 1)[0]
    player = source('CvPlayerAI.cpp')
    consider = body(player, 'bool CvPlayerAI::AI_considerOffer(')
    gate_call = consider.index('AI_prDenyHelp()')
    first_gate = body(consider[consider.rindex('if (', 0, gate_call):], 'if (')
    uwai = body(source('UWAIAgent.cpp'), 'bool UWAI::Player::considerPlea(')
    start = uwai.index('scaled rAcceptProb')
    end = uwai.index('return true;', uwai.index('scaled::hash(', start))

    # Optional scalars ride the leader-defaults copy. Contact initiation keeps
    # using its existing divisor, so a reaction override cannot schedule gifts.
    loader = source('CvXMLLoadUtilitySet.cpp')
    assert loader.index('new T(*pDefaultClassInfo)') < loader.index('pClassInfo->read(this)')
    for tag in TAGS:
        assert header.index('int m_iWonderConstructRand;') < header.index('int m_' + tag + ';')
    assert 'AI_contactRoll(CONTACT_GIVE_HELP,' in body(player, 'void CvPlayerAI::AI_doDiplo(')
    contact = body(player, 'bool CvPlayerAI::AI_contactRoll(')
    assert 'getContactRand(eContact)' in contact and all(t[1:] not in contact for t in TAGS)

    substitutions = {
        'INITIALIZERS': ', '.join(re.search(r'\bm_' + t + r'\([^()]*\)', constructor).group()
                                  for t in TAGS),
        'GETTERS': '\n'.join(body(header, 'int get' + t[1:] + '(') for t in TAGS),
        'READ': body(reader[reader.rindex('if (', 0, reader.index('"' + TAGS[0] + '"')):], 'if ('),
        'READ_DECL': re.search(r'static bool readPersonalityValue\([^;]+;', header).group(),
        'READ_VALUE': body(info, 'bool CvLeaderHeadInfo::readPersonalityValue('),
        'DENIAL': body(player, 'scaled CvPlayerAI::AI_prDenyHelp() const'),
        'FIRST_GATE': first_gate,
        'UWAI_GATE': uwai[start:end + len('return true;')],
    }
    assert all(t in substitutions['READ'] for t in TAGS)
    return re.sub(r'@([A-Z_]+)@', lambda m: substitutions[m[1]], (HERE / 'aid.cpp.in').read_text())


def main():
    with tempfile.TemporaryDirectory() as tmp:
        unit = Path(tmp) / 'aid.cpp'
        exe = Path(tmp) / 'aid'
        unit.write_text(fixture())
        subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++03', '-pedantic-errors',
                        '-fno-exceptions', '-I', str(DLL), '-Wall', '-Wextra', '-Werror', str(unit), '-o', str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
    print('PASS: optional plea XML, defaults and overrides, legacy odds and both C++ gates '
          'for all 101 percentages across 2048 hash bins')


if __name__ == '__main__':
    main()
