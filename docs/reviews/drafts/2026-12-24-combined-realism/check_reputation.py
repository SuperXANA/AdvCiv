"""Check a partial type patch against the combined Claude draft, never a live checkout."""
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import run, check_output
import os
import re
import sys

source = Path(sys.argv[1]).resolve()
patch = Path(__file__).with_name("reputation-types.patch").resolve()
pin = '3e2373a418af7019cc169eadc592bd22464e2cf0'
files = {
    "CvInfo_Civilization.cpp": "94293fe625d051f55fa49c4fa6366abffe8306e6",
    "CvInfo_Civilization.h": "18d0e59d048c6a913c7d54c6a76e781d9861de56",
    "CvEnums.h": "9992c1710653ee39810ce050dbbb3d5af7b6eb43",
    "CvEnumMacros.h": "5931da8e124a19f904e4deb0f2a726a00527077c",
    "CvStructs.h": "3ed5c9f2fa03fa697f2ba7f8e157199b9c27d7c0",
    "CvPlayerAI.cpp": "ec47ca27b74f8e4e91bb2bb1d53ee25d22438eff",
    "CvXMLLoadUtility.h": "02d9bc0b7f3fb2d9f37c6509daef0789aa6df293",
    "CvXMLLoadUtilitySet.cpp": "3d4b8ae823657ac75042a04fe6356bd3c361882f",
    "CvXMLLoadUtilityInit.cpp": "4f3cd411cf5d5234ff3719e5ea493cc8e76b2a86"
}


def cut(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def compile_members(folder):
    dll = folder / 'CvGameCoreDLL'
    def read(name):
        return (dll / name).read_text(encoding='latin-1')
    cpp = read('CvInfo_Civilization.cpp')
    header = read('CvInfo_Civilization.h')
    body = r'''
#include <cassert>
#include <climits>
#include <cstddef>
#define ENABLE_XML_FILE_CACHE 0
#define FAssertBounds(lo,hi,x) ((void)0)
enum { NUM_MEMORY_TYPES = 2 };
struct Globals { int n; int getNumReputationInfos() const { return n; } } GC = {2};
'''
    body += cut(read('CvEnumMacros.h'), '#define NUM_ENUM_TYPES(', '// Increment/decrement')
    body += cut(read('CvEnumMacros.h'), '#define DEFINE_INCREMENT_OPERATORS(', '#define MAKE_INFO_ENUM')
    body += cut(read('CvEnumMacros.h'), '#define ENUM_START(', '// For enumerators')
    body += cut(read('CvEnums.h'), 'ENUM_START(ReputationEffect,', '// XANA: 11-15-2025 Reputation System for Advanced Civ')
    body += cut(read('CvStructs.h'), 'struct ReputationAttitudeInfo', '// XANA: 05-02-2026')
    body += 'struct CvLeaderHeadInfo {\n'
    body += cut(header, 'int getGoodReputationAttitudeChange(', '// XANA:')
    body += cut(header, 'ReputationAttitudeInfo* m_pReputationAttitudeChanges;', '// XANA:')
    body += '};\nstruct CvReputationInfo { int* m_paiEffectOnModify;\n'
    body += cut(header, 'ReputationEffectTypes getEffectOnModify(', 'bool getLinkedMemory')
    body += '};\n'
    body += cut(cpp, 'int CvLeaderHeadInfo::getGoodReputationAttitudeChange(', '// XANA:')
    body += cut(cpp, 'ReputationEffectTypes CvReputationInfo::getEffectOnModify(', 'bool CvReputationInfo::read(')
    body += r'''
int main() {
    CvLeaderHeadInfo info = {NULL, NULL};
    assert(info.getReputationEffect(0,0) == NO_REPUTATION_EFFECT);
    assert(info.getBadReputationAttitudeChangeLimit(0) == 0);
    ReputationAttitudeInfo records[2] = {{1,2,3,-1,4,-5},{6,7,8,-9,10,-11}};
    ReputationEffectTypes effects[] = {NO_REPUTATION_EFFECT,REPUTATION_EFFECT_INCREASE,
                                      REPUTATION_EFFECT_DECREASE,NO_REPUTATION_EFFECT};
    int signs[2] = {-5, 3};
    CvReputationInfo rep = {signs};
    info.m_pReputationAttitudeChanges = records;
    info.m_paeReputationEffectMemories = effects;
    assert(info.getGoodReputationAttitudeChange(0)==1);
    assert(info.getGoodReputationAttitudeChangeDivisor(0)==2);
    assert(info.getGoodReputationAttitudeChangeLimit(0)==3);
    assert(info.getBadReputationAttitudeChange(1)==-9);
    assert(info.getBadReputationAttitudeChangeDivisor(1)==10);
    assert(info.getBadReputationAttitudeChangeLimit(1)==-11);
    for (int i=-1; i<3; ++i) {
        for (int j=-1; j<3; ++j)
            assert(info.getReputationEffect(i,j)==
                ((i>=0 && i<2 && j>=0 && j<2) ? effects[i*2+j] : NO_REPUTATION_EFFECT));
    }
    assert(info.getGoodReputationAttitudeChange(-1)==0);
    assert(info.getBadReputationAttitudeChangeLimit(2)==0);
    assert(rep.getEffectOnModify(-1)==NO_REPUTATION_EFFECT);
    assert(rep.getEffectOnModify(0)==REPUTATION_EFFECT_DECREASE);
    assert(rep.getEffectOnModify(1)==REPUTATION_EFFECT_INCREASE);
    assert(rep.getEffectOnModify(2)==NO_REPUTATION_EFFECT);
    GC.n = INT_MAX;
    assert(info.getReputationEffect(1,1)==NO_REPUTATION_EFFECT);
}
'''
    for name in files:
        if name not in ('CvEnums.h', 'CvEnumMacros.h'):
            assert not re.search(r'\b(ReputationEffect|ReputationAttitudeChangeInfo)\b', read(name))
    binary = folder / 'check'
    run([os.environ.get('CXX','g++'), '-std=c++03','-fno-exceptions','-pedantic-errors',
         '-Wall','-Wextra','-Werror','-x','c++','-','-o',str(binary)], input=body, text=True, check=True)
    run([binary], check=True)


with TemporaryDirectory() as tmp:
    work = Path(tmp)
    (work/'CvGameCoreDLL').mkdir()
    for name in files:
        path = 'CvGameCoreDLL/' + name
        if (source/'.git').exists():
            data = check_output(['git','-C',str(source),'show',pin+':'+path])
        else:
            data = (source/path).read_bytes()
        if check_output(['git','hash-object','--stdin'],input=data).decode().strip()!=files[name]:
            sys.exit('Source differs from ' + pin + ' in ' + name)
        (work/path).write_bytes(data)
    run(['git','apply','--whitespace=error',str(patch)],cwd=work,check=True)
    compile_members(work)
print("PASS - isolated reputation declarations and accessors only")
