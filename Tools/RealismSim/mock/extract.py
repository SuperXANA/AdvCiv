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
open('RealismImpl.gen.h','w').write(cpp[a:b]+"\n")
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
