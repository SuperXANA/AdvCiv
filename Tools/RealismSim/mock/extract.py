# Pulls the realism code out of the real sources so that it can be compiled
# against the mock world. Not part of the mod.
import sys
import xml.etree.ElementTree as ET
import os
HERE=os.path.dirname(os.path.abspath(__file__))
SRC=os.path.join(HERE,'..','..','..','CvGameCoreDLL','')
os.chdir(HERE)
TAG="// XANA: 05-02-2026 Realism System for Civ4 Game Artificial Intelligence"
cpp=open(SRC+'CvPlayerAI.cpp',encoding='latin-1').read()
a=cpp.index("/*\tHow AI players perceive what others do"); a=cpp.rindex(TAG,0,a)
b=cpp.index(TAG, cpp.index("AttitudeTypes CvPlayerAI::AI_getEffectiveAttitude", a))
# Include native cache updates and the entire count path, including coupled
# requests. The mock supplies storage and player/team queries only.
def function(signature, source=cpp):
    start = source.index(signature)
    return source[start:source.index("\n}", start) + 2] + "\n"

# Exercise the real setup hook, including a no-op on the earlier source.
game = open(SRC + 'CvGame.cpp', encoding='latin-1').read()
regenerate = function('void CvGame::regenerateMap(', game)
setup = function('void CvGame::setInitialItems(', game)
begin = regenerate.index('\n', regenerate.index('m_initialRandSeed.uiMap ='))
end = regenerate.index('CvMapGenerator::GetInstance().generateRandomMap();')
if not (regenerate.index('getWBMapScript()') < begin < end <
        regenerate.index('m_iElapsedGameTurns = 0;') < regenerate.index('setInitialItems();') and
        setup.index('ts.changeCivs();') < setup.index('it->AI_initMemory();') <
        setup.index('regenerateMap(true);')):
    sys.exit('Map initialization order changed, review the regeneration fixture')
with open('Regeneration.gen.h', 'w') as out:
    out.write(regenerate[begin:end])

hooks = ["void AI_changeCachedAttitude", "int AI_getMemoryAttitude",
         "int AI_getMemoryCount", "void AI_changeMemoryCount",
         "void AI_setMemoryCount", "void AI_rememberEvent"]
with open('RealismImpl.gen.h', 'w') as out:
    # No replacements in the calculation. Observe the locals before recall.
    code = cpp[a:b]
    anchor = '\tAI_updateTrustTarget(eSubject, kProfile, arObservations);'
    if code.count(anchor) != 1:
        sys.exit("Missing or ambiguous event trace point")
    probe = '\ttrace.observe(eSubject, rBaseWeight, rSurprise, rStakes, rOutcome, kProfile.rTrust);\n'
    out.write(code.replace(anchor, probe + anchor) + "\n")
    for hook in hooks:
        out.write(function(hook.replace(" ", " CvPlayerAI::") + "("))
h=open(SRC+'CvPlayerAI.h',encoding='latin-1').read()
a=h.index("\t/*\t0: The realism system is off."); b=h.index(TAG,a)
c=h.index("\t// Once per turn: records changed conditions as deeds"); d=h.index(TAG,c)
open('RealismDecl.gen.h','w').write("public:\n"+h[a:b]+"protected:\n"+h[c:d]+"\n")
enums=open(SRC+'CvEnums.h',encoding='latin-1').read()
a=enums.index("ENUM_START(Memory, MEMORY)"); b=enums.index("ENUM_END(Memory, MEMORY)",a)+len("ENUM_END(Memory, MEMORY)")
open('MemoryEnum.gen.h','w').write(enums[a:b]+"\n")
a=enums.index(TAG); b=enums.index(TAG,a+10)
open('RealismEnums.gen.h','w').write(enums[a:b]+"\n")


# Guard the shipped XML separately from the mock override and omission tests.
defines = ET.parse(os.path.join(SRC, '..', 'Assets', 'XML', 'AI_Variables_GlobalDefines.xml'))
ns = {'x': 'x-schema:CIV4GlobalDefinesSchema.xml'}
for name, default in [('REALISM_MIN_MEMORIES_PER_PLAYER', 4),
                      ('REALISM_MEMORIES_PER_CONTACT', 24),
                      ('REALISM_MAX_ADAPTIVE_MEMORIES', 384)]:
    values = [d.findtext('x:iDefineIntVal', namespaces=ns) for d in defines.findall('x:Define', ns)
              if d.findtext('x:DefineName', namespaces=ns) == name]
    if values != [str(default)]:
        sys.exit('Expected one %s = %d, got %r' % (name, default, values))

# Compile through the return of the one-sided branch, including all earlier vetoes.
# Do not silently fall through to a mock result if a case misses that branch.
def one_sided(source):
    start = source.index('bool CvPlayerAI::AI_considerOffer(')
    end = source.index('if (!AI_checkResourceLimits(', start)
    result = source[start:end]
    if 'return bAccept; // </advc.130o>' not in result:
        sys.exit('One-sided offer exit changed, review the fixture')
    return result + '(void)iPessimisticVal; FErrorMsg("Not a one-sided offer"); return false;\n}\n'


uwai = open(SRC + 'UWAIAgent.cpp', encoding='latin-1').read()
current = one_sided(cpp)
gate = 'AI_getEffectiveAttitude(ePlayer, false) <= eNoHelpThresh'
if current.count(gate) != 1:
    sys.exit('Expected one unforced effective plea check')
# Without a second checkout, undo the single edited condition for the old policy.
# To check historical sources directly, provide paths to the two CvPlayerAI.cpp files.
old = current.replace(gate, 'AI_getAttitude(ePlayer, false) <= eNoHelpThresh')
vanilla = old.replace('AI_getEffectiveAttitude(ePlayer)', 'AI_getAttitude(ePlayer)')
start = vanilla.index('if (AI_getRealismMode() >= 2')
vanilla = vanilla[:start] + vanilla[vanilla.index('iThreshold -= kPlayer.', start):]
if 'REALISM_PREVIOUS_CPP' in os.environ:
    old = one_sided(open(os.environ['REALISM_PREVIOUS_CPP'], encoding='latin-1').read())
if 'REALISM_BASE_CPP' in os.environ:
    vanilla = one_sided(open(os.environ['REALISM_BASE_CPP'], encoding='latin-1').read())

# Use the native rapport signature, including any default argument.
with open('OfferRapport.gen.h', 'w') as out:
    out.write(next(line for line in h.splitlines() if 'int AI_getRapportValue(' in line) + '\n')

with open('OfferImpl.gen.h', 'w', encoding='utf-8') as out:
    for line in cpp.splitlines():
        if 'int const iREALISM_SHIFT_' in line or 'int const iREALISM_UNSHIFT_' in line:
            out.write(line + '\n')
    for sig in ('int CvPlayerAI::AI_getRealismMode(', 'bool CvPlayerAI::AI_isRealismRelevant(',
                'DiplomacyProfile const* CvPlayerAI::AI_profile(', 'int CvPlayerAI::AI_getRapportValue(',
                'void CvPlayerAI::AI_updateAttitudeShift(', 'int CvPlayerAI::AI_getTrustValue(',
                'int CvPlayerAI::AI_getAttitudeShift(', 'int CvPlayerAI::AI_getAttitudeVal(',
                'AttitudeTypes CvPlayerAI::AI_getAttitudeFromValue(',
                'AttitudeTypes CvPlayerAI::AI_getEffectiveAttitude(', 'scaled CvPlayerAI::AI_prDenyHelp('):
        out.write(function(sig))
    out.write(next(line for line in uwai.splitlines() if 'int const iMaxReparationUtility =' in line) + '\n')
    out.write(function('scaled UWAI::Team::reparationsToHuman(', uwai))
    for name in ('Demand', 'Plea'):
        body = function('bool UWAI::Player::consider' + name + '(', uwai)
        out.write(body.replace('\n{', '\n{\n    ++o.' + name.lower() + 'Calls;', 1))
    out.write(current)
    out.write(old.replace('CvPlayerAI::AI_considerOffer(', 'CvPlayerAI::beforeFix(', 1))
    out.write(vanilla.replace('CvPlayerAI::AI_considerOffer(', 'CvPlayerAI::vanilla(', 1))

# Exercise the actual CyPlayer forwarding code without linking the game or Boost.Python.
cy_h = open(SRC + 'CyPlayer.h', encoding='latin-1').read()
cy_cpp = open(SRC + 'CyPlayer.cpp', encoding='latin-1').read()
binding = open(SRC + 'CyPlayerInterface2.cpp', encoding='latin-1').read()
methods = ('AI_getAttitude', 'AI_getEffectiveAttitude', 'AI_getHelpRequestAttitudeThreshold')
with open('CyPlayer.gen.h', 'w') as out:
    out.write('struct CyPlayer { CvPlayerAI* m_pPlayer;\n')
    for name in methods:
        if binding.count('.def("%s", &CyPlayer::%s,' % (name, name)) != 1:
            sys.exit('Missing or ambiguous CyPlayer export: ' + name)
        out.write(next(line for line in cy_h.splitlines() if 'AttitudeTypes ' + name + '(' in line) + '\n')
    out.write('};\n')
    for name in methods:
        out.write(function('AttitudeTypes CyPlayer::' + name + '(', cy_cpp))
