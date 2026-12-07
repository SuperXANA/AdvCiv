"""Parse the Python 2 module and execute its actual display-filter method with stubs."""
import sys
import types
import warnings
import xml.etree.ElementTree as ET
from pathlib import Path
warnings.filterwarnings('ignore', category=DeprecationWarning)
from lib2to3.refactor import RefactoringTool, get_fixers_from_package

class Rand:
    def __init__(self): self.calls = 0
    def get(self, n, tag): self.calls += 1; return 0
rand = Rand()
player = types.SimpleNamespace(AI_getAttitude=lambda i: 0, getCivilizationType=lambda: 0, getLeaderType=lambda: 0, getPower=lambda: 10)
gc = types.SimpleNamespace(getPlayer=lambda i: player, getActivePlayer=lambda: player, getASyncRand=lambda: rand, getNumCivilizationInfos=lambda: 1, getNumLeaderHeadInfos=lambda: 1)
cv = types.ModuleType('CvPythonExtensions')
cv.CyGlobalContext = lambda: gc
cv.CyGame = lambda: types.SimpleNamespace(getActivePlayer=lambda: 3)
cv.CyDiplomacy = lambda: None
cv.AttitudeTypes = types.SimpleNamespace(NUM_ATTITUDE_TYPES=1)
cv.DiplomacyPowerTypes = types.SimpleNamespace(NUM_DIPLOMACYPOWER_TYPES=1)
cv.true, cv.false = True, False
sys.modules['CvPythonExtensions'] = cv
sys.modules['CvUtil'] = types.ModuleType('CvUtil')
ph = types.ModuleType('PyHelpers'); ph.PyPlayer = object
sys.modules['PyHelpers'] = ph
repo = Path(sys.argv[1])
source = (repo / 'Assets/Python/CvDiplomacy.py').read_text()
assert source == (repo / 'Python/CvDiplomacy.py').read_text()
converted = str(RefactoringTool(get_fixers_from_package('lib2to3.fixes')).refactor_string(source, 'CvDiplomacy.py'))
namespace = {}
exec(compile(converted, 'CvDiplomacy.py', 'exec'), namespace)
obj = namespace['CvDiplomacy'].__new__(namespace['CvDiplomacy'])
obj.iLastResponseID = 12
obj.diploScreen = types.SimpleNamespace(getWhoTradingWith=lambda: 7)

class Info:
    def __init__(self, kind, text): self.kind, self.text, self.calls, self.queued = kind, text, [], []
    def getType(self): return self.kind
    def getDynamicDiplomacyTextForPlayers(self, *args): self.calls.append(args); return self.text
    def queueDynamicDiplomacyText(self, *args): self.queued.append(args)
    def getNumResponses(self): return 1
    def getAttitudeTypes(self, *args): return False
    getCivilizationTypes = getLeaderHeadTypes = getDiplomacyPowerTypes = getAttitudeTypes
    def getNumDiplomacyText(self, i): return 1
    def getDiplomacyText(self, i, j): return 'XML fallback'

ai = Info('AI_DIPLOCOMMENT_GREETINGS', 'Grüße, Reisender.'.encode('utf-8'))
generated_key = 'TXT_KEY_ADVC_LLM_DIPLOMACY_LINE'
assert obj.filterUserResponse(ai, True) == (generated_key, ('Grüße, Reisender.',))
assert ai.calls == [(7, 3)] and not ai.queued and obj.iLastResponseID == -1 and rand.calls == 0
empty = Info('AI_DIPLOCOMMENT_GREETINGS', b'')
assert obj.filterUserResponse(empty, True) == 'XML fallback'
assert empty.calls == [(7, 3)] and empty.queued == [(7, 3, 'XML fallback')] and rand.calls == 1
user = Info('USER_DIPLOCOMMENT_WAR', b'Generated button text')
assert obj.filterUserResponse(user, True) == 'XML fallback'
assert not user.calls and not user.queued and rand.calls == 2
assert obj.filterUserResponse(ai) == 'XML fallback'
assert ai.calls == [(7, 3)] and not ai.queued and rand.calls == 3

displayed = []
obj.diploScreen.setAIString = lambda text, args: displayed.append((text, args))
obj.diploScreen.setAIComment = lambda *_: None
obj.determineResponses = obj.performHeadAction = lambda *_: None
gc.getDiplomacyInfo = lambda _: ai
obj.setAIComment(0, 'argument')
obj.setAIComment(0)
assert displayed == [('XML fallback', ('argument',)), (generated_key, ('Grüße, Reisender.',))]
text = ET.parse(repo / 'Assets/XML/Text/AdvCiv_LlmDiplomacy.xml').getroot()[0]
assert text[0].text == generated_key and len(text) == 6
assert all(language.text == '%s1' for language in text[1:])
assert ai.calls == [(7, 3), (7, 3)] and not ai.queued
obj.diploScreen = types.SimpleNamespace(getWhoTradingWith=lambda: -1)
assert obj.filterUserResponse(ai, True) == '' and ai.calls == [(7, 3), (7, 3)]
print('PASS Python 2 grammar, UTF-8 AI getter, asynchronous queue on XML fallback, unchanged parameterized lines and user buttons')
