"""Regenerate ids.json offline from five pinned XML files in three git worktrees.

Run python data/extract.py MLPCIV_MASTER ADV_114 MLPCIV_VARIANT > regenerated.json
and compare with data/ids.json. Use original Git blobs (line endings included).
Checks each XML against its pinned Git object and resolves links by identifier.
"""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

MASTER = '9faacb174ee127e6a40f88159a49e1a9b86d2a2d'
BASE = '5970334b64a875b5cdb370c94fc9a98db4eacda6'
VAR = 'd57dee462d68ff7273b5dcd374ec1e630f6e6165'
LEADERS = 'Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml'
CIVS = 'Assets/XML/Civilizations/CIV4CivilizationInfos.xml'
PERSONALITIES = 'Assets/XML/Civilizations/CIV4LeaderPersonalityInfos.xml'
VICTORIES = 'Assets/XML/GameInfo/CIV4VictoryInfo.xml'


def extract(master, base, variant):
    sources = {}

    def rows(name, folder, rev, path, expected, tag):
        data = (folder / path).read_bytes()
        blob = hashlib.sha1(b'blob %d\x00' % len(data) + data).hexdigest()
        if blob != expected:
            raise ValueError('Unexpected Git blob in %s, expected %s. Check line endings.' %
                             (folder / path, expected))
        repo = 'AdvCiv' if rev == BASE else 'MLPCiv'
        url = 'https://github.com/SuperXANA/%s/blob/%s/%s' % (repo, rev, path)
        sources[name] = dict(url=url, git_blob=blob)
        root = ET.fromstring(data)
        for node in root.iter():
            node.tag = node.tag.rsplit('}', 1)[-1]
        records = {}
        for node in root.iter(tag):
            key = node.findtext('Type')
            if not key or key in records or not key.isascii():
                raise ValueError('Invalid XML key %r in %s' % (key, path))
            records[key] = node
        return records

    leaders = rows('leaders', master, MASTER, LEADERS,
                   '8a4c160d3d650649615a229e0245b97879f9ccb0', 'LeaderHeadInfo')
    civs = rows('civilizations', master, MASTER, CIVS,
                'e7d597e5190b988848ae8c7b2ef00507fbd2ca05', 'CivilizationInfo')
    wins = rows('victories', base, BASE, VICTORIES,
                '8312d28656b318a7bd4ae4076a2cd36781d75e07', 'VictoryInfo')
    mappings = rows('variant_links', variant, VAR, LEADERS,
                    '2ea211db32912fb332f96b2a6897b6d218685536', 'LeaderHeadInfo')
    registered = rows('variant_ids', variant, VAR, PERSONALITIES,
                      'bedcc42c209f56382a2e352e3af80f25e8cd3424', 'LeaderPersonalityInfo')
    if leaders.keys() != mappings.keys():
        raise ValueError('Leader keys differ on the two branches')

    available = {k: [] for k in leaders}
    unknown = {}
    for civ, row in civs.items():
        for ref in row.findall('Leaders/Leader'):
            leader = ref.findtext('LeaderName')
            if ref.findtext('bLeaderAvailability') == '1':
                if leader in available:
                    available[leader].append(civ)
                else:
                    unknown.setdefault(leader, []).append(civ)
    traits = {k: [] for k in leaders}
    for leader, row in mappings.items():
        for ref in row.findall('Personalities/Personality'):
            key = ref.findtext('PersonalityType')
            if key not in registered:
                raise ValueError('Unknown personality %s' % key)
            if int(ref.findtext('iWeight')) > 0:
                traits[leader].append(key)

    excluded = ['LEADER_BARBARIAN', 'LEADER_DEFAULTS']
    return dict(
        leaders=list(leaders), excluded=excluded,
        civilizations=available,
        ai_civilizations=[k for k, row in civs.items() if row.findtext('bAIPlayable') == '1'],
        human_civilizations=[k for k, row in civs.items() if row.findtext('bPlayable') == '1'],
        unknown_leader_references=unknown,
        unmapped=[k for k in leaders if k not in excluded and not available[k]],
        personalities=traits,
        victories=[k for k in wins if k != 'VICTORY_SCORE'],
        all_victories=list(wins), sources=sources,
        notes=[
            'Lists follow XML order. All IDs are ASCII. Mappings use bLeaderAvailability=1.',
            'The six-condition fixture omits VICTORY_SCORE (bTargetScore=1, bPermanent=1). '
            'The base XML supplies all seven identifiers. Actual enabled conditions depend on the game.',
            'Personality keys with positive weight come from the separate MLPCiv '
            'LeaderPersonalityVariantSystem branch. LEADER_CBP has an additional test personality. '
            'These keys are for a prospective variant workload.'
        ])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['master', 'base', 'variant']:
        parser.add_argument(name, type=Path)
    print(json.dumps(extract(**vars(parser.parse_args())), indent=2))
