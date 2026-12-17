"""Synthetic snapshots for the AdvCiv 1.14 Realism hover. Python 3.8+."""
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from dataclasses import dataclass
from fractions import Fraction

from hover_reader import Hover

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CPP = ROOT / 'CvGameCoreDLL' / 'CvGameTextMgr.cpp'
XML = ROOT / 'Assets' / 'XML' / 'Text' / 'CIV4GameText_Realism.xml'
PREFIX = 'TXT_KEY_REALISM_'
LANGS = ('English', 'French', 'German', 'Italian', 'Spanish')
ATTITUDES = ('Furious', 'Annoyed', 'Cautious', 'Pleased', 'Friendly')
SLOT = re.compile(r'%([sd])(\d+)(?:_\w+)?')
CONTEXTS = ('KEPT_AGREEMENTS', 'RELIGION_CHANGE', 'CIVIC_CHANGE',
            'TRADED_WITH_ENEMY', 'WAR_ON_ENEMY')
HOVER = Hover(CPP.read_text(encoding='ascii'))


def check(test, detail):
    if not test:
        raise AssertionError(detail)


def text_table():
    xml = ET.parse(XML).getroot()
    check(xml.tag == 'Civ4GameText', xml.tag)
    entries = {}
    for row in xml:
        key = row.findtext('Tag')
        check(row.tag == 'TEXT' and tuple(n.tag for n in row) == ('Tag',) + LANGS, key)
        check(key not in entries, 'Duplicate ' + key)
        forms = {lang: row.findtext(lang) for lang in LANGS}
        for lang, txt in forms.items():
            check(txt.strip() and '%' not in SLOT.sub('', txt), (key, lang, txt))
            check(sorted(SLOT.findall(txt)) == sorted(SLOT.findall(forms['English'])), (key, lang))
        entries[key] = forms
    check(set(entries) == HOVER.keys, set(entries) ^ HOVER.keys)
    return entries


TEXT = text_table()
# Two existing AdvCiv texts are offline stand-ins for GC.getInfo(MemoryTypes).
# No MemoryTypes text is installed by this kit. Source is in the README.
DESCRIPTIONS = {
    1: '"You declared war on our friends!"',
    16: '"You agreed to come to our aid in wartime."',
}


def nearest(x):
    return (-1 if x < 0 else 1) * int(abs(x) + Fraction(1, 2))


def band(x):
    return ((2 * max(-100, min(100, x)) + 201) * 11) // 402


def tip(trust, bond, rapport, previous=0):
    score = nearest(Fraction(60 * trust + 40 * (bond - rapport), 100))
    if abs(score) >= 20:
        return 1 if score > 0 else -1
    if abs(score) < 12 or (score > 0) != (previous > 0):
        return 0
    return previous


def predict(*deeds):
    """(signed deed weight, memory number, context) at full vividness and similarity."""
    weighted = [(w if w > 0 else 2*w, i) for i, (w, _, _) in enumerate(deeds)]
    net = sum(w for w, _ in weighted)
    if net == 0:
        return dict(target=0)
    choose = max if net > 0 else min
    _, index = choose(weighted, key=lambda pair: pair[0])
    outcome, memory, context = deeds[index]
    return dict(target=nearest(Fraction(100 * net, 100 + abs(net))),
                outcome=outcome, memory=memory, context=context)


@dataclass(frozen=True)
class State:
    trust: int = 0
    target: int = 0
    bond: int = 0
    rapport: int = 0
    previous: int = 0
    base: int = 2
    team: int = None
    stored: int = None       # inject a specific stored shift for boundary tests
    context: str = ''
    outcome: int = 0
    memory: int = -1
    description: str = None
    mode: int = 2
    relevant: bool = True
    initialized: bool = True
    debug: bool = False
    war: bool = False
    human_team: bool = False
    always_war: bool = False
    locked: bool = False
    us_vassal: bool = False  # observer is vassal of target
    them_vassal: bool = False
    us_other: bool = False   # observer is vassal of a third party
    them_other: bool = False
    count: int = 0

    def shift(self):
        if self.mode < 2 or self.us_vassal or self.them_vassal:
            return 0
        if self.stored is not None:
            return self.stored
        return tip(self.trust, self.bond, self.rapport, self.previous)


def show(s, language='English', hover=HOVER):
    """Return rendered plain text and the sequence of selected XML keys."""
    keys = []
    def translate(name, *args):
        keys.append(name[len(PREFIX):])
        txt = TEXT[name][language]
        slots = SLOT.findall(txt)
        check(sorted(int(n) for _, n in slots) == list(range(1, len(args)+1)), (name, args))
        for kind, n in slots:
            check(type(args[int(n)-1]) is (int if kind == 'd' else str), (name, args))
        return SLOT.sub(lambda m: str(args[int(m[2])-1]), txt)

    def info(code):
        def description():
            check(0 <= code < 37, ('invalid MemoryTypes lookup', code))
            return DESCRIPTIONS.get(code, '') if s.description is None else s.description
        return {'getTextKeyWide': lambda: ATTITUDES[code], 'getDescription': description}

    profile = {'iTrustTarget': s.target, 'iReasonOutcome': s.outcome,
               'eReasonMemory': s.memory, 'eReasonContext': s.context}
    memory = {'profile': lambda p: profile, 'isInitialized': lambda: s.initialized,
              'getNumMemories': lambda: s.count}
    teams = [
        {'getID': lambda: 0, 'isHuman': lambda: s.human_team,
         'isAtWar': lambda t: s.war, 'isAVassal': lambda: s.us_vassal or s.us_other,
         'isVassal': lambda t: s.us_vassal and t == 1,
         'AI_getAttitude': lambda t: s.base if s.team is None else s.team},
        {'getID': lambda: 1, 'isVassal': lambda t: s.them_vassal and t == 0},
    ]

    def contact(target, willingness):
        check(target == 1 and willingness is False, 'Do not evaluate willingness in a hover')
        return not s.always_war and not (s.war and (s.locked or s.us_vassal or
                s.them_vassal or s.them_other or s.us_other))

    player = {'getTeam': lambda: 0, 'memory': lambda: memory,
              'AI_isRealismRelevant': lambda p: s.relevant, 'canContact': contact,
              'AI_getAttitude': lambda p: s.base,
              'AI_getEffectiveAttitude': lambda p: min(4, max(0, s.base + s.shift())),
              'AI_getAttitudeShift': lambda p: s.shift(), 'AI_getBond': lambda p: band(s.bond),
              'AI_getTrustLevel': lambda p: band(s.trust), 'AI_getTrustValue': lambda p: s.trust,
              'AI_getBondValue': lambda p: s.bond, 'AI_getTrustTarget': lambda p: s.target,
              'AI_getRapportValue': lambda p: s.rapport}
    env = {'CvPlayerAI::AI_getRealismMode': lambda: s.mode, 'CvWString': str,
           'NEWLINE': '\n', 'false': False, 'GC': {'getInfo': info},
           'gDLL': {'getText': translate}, 'TEXT_COLOR': lambda color: color,
           'CvWString::format': lambda fmt, color, label: fmt % label,
           'GET_TEAM': lambda t: teams[t], 'TEAMID': lambda p: p,
           'ATTITUDE_FURIOUS': 0, 'ATTITUDE_FRIENDLY': 4, 'TRUSTLEVEL_GUARDED': 5,
           'range': lambda x, lo, hi: max(lo, min(hi, x)),
           'NO_AI_MEMORY_CONTEXT': '', 'NO_MEMORY': -1, 'NUM_MEMORY_TYPES': 37}
    env.update({'AI_MEMORY_CONTEXT_' + c: c for c in CONTEXTS})
    return hover.run(env, player, s.debug), keys
