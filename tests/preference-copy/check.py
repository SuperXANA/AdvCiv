#!/usr/bin/env python3
"""Actual enclosing preference classes/loaders; XML tree and record reads stubbed."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
directory = Path(os.environ.get('PREFERENCE_SOURCE_DIR', str(root / 'CvGameCoreDLL')))
classes, implementations = [], []
for filename, kind in [('CvInfo_Civilization', 'Tech'), ('CvInfo_RandomEvent', 'Event'), ('CvInfo_Unit', 'Unit')]:
    name = 'Cv' + kind + 'PreferenceInfo'
    h = (directory / (filename + '.h')).read_text()
    s = (directory / (filename + '.cpp')).read_text()
    a = h.index('class ' + name + ' :')
    classes.append(h[a:h.index('\n};', a) + 4])
    a = s.index(name + '::' + name + '(')
    end = s.index('{', s.index('bool ' + name + '::read(', a)) + 1
    depth = 1
    while depth:
        depth += (s[end] == '{') - (s[end] == '}')
        end += 1
    implementations.append(s[a:end])

records_source = (directory / 'CvXMLStructs.cpp').read_text()
helpers = records_source[records_source.index('namespace\n'):records_source.index('// XANA: 04-26-2025')]

prefix = r'''
#include <cassert>
#include <cstddef>
#include <cstring>
#include <string>
#include <vector>
#include <iostream>
#define SAFE_DELETE_ARRAY(p) do { delete[] p; p = NULL; } while (0)
#define FAssertBounds(a,b,i) assert((i) >= (a) && (i) < (b))
#define FOR_EACH_ENUM(E) for (int eLoop##E = 0; eLoop##E < GC.getNum##E##Infos(); ++eLoop##E)
typedef int TechTypes;
typedef int EventTypes;
typedef int UnitCombatTypes;
typedef int UnitClassTypes;
typedef int UnitTypes;
enum { NO_TECH=-1, NO_EVENT=-1, NO_UNITCOMBAT=-1, NO_UNITCLASS=-1, NO_UNIT=-1,
       NO_LEADER=-1, NO_CIVILIZATION=-1 };
enum LeaderHeadTypes { FIRST_LEADER, SECOND_LEADER };
enum CivilizationTypes { FIRST_CIVILIZATION, SECOND_CIVILIZATION };
typedef std::string CvString;
class CvXMLLoadUtility;
// Constructors mirror pinned 1.14 CvInfo_Base.cpp:6-12; read remains a stub.
int unsupportedBaseCopies = 0;
#define FErrorMsg(message) ((void)(++unsupportedBaseCopies))
struct CvInfoBase {
    bool m_bGraphicalOnly;
    CvInfoBase();
    CvInfoBase(CvInfoBase const&);
    bool read(CvXMLLoadUtility*);
};
CvInfoBase::CvInfoBase() : m_bGraphicalOnly(false) {}
// Parameter name omitted solely to avoid an unused-parameter host warning.
CvInfoBase::CvInfoBase(CvInfoBase const&)
{
    FErrorMsg("Copy-ctor not implemented");
}
struct Globals {
    struct Info {
        char const* type;
        char const* getType() const { return type; }
    };
    int count;
    int getNumTechInfos() const { return count; }
    int getNumEventInfos() const { return count; }
    int getNumUnitCombatInfos() const { return count; }
    int getNumUnitClassInfos() const { return count; }
    int getNumUnitInfos() const { return count; }
    int getNumLeaderHeadInfos() const { return 2; }
    int getNumCivilizationInfos() const { return 2; }
    Info getInfo(LeaderHeadTypes id) const {
        assert(id >= FIRST_LEADER && id <= SECOND_LEADER);
        Info info = {id == FIRST_LEADER ? "LEADER_DECA" : "LEADER_OTHER"};
        return info;
    }
    Info getInfo(CivilizationTypes id) const {
        assert(id >= FIRST_CIVILIZATION && id <= SECOND_CIVILIZATION);
        Info info = {id == FIRST_CIVILIZATION ? "CIVILIZATION_SIREN" : "CIVILIZATION_OTHER"};
        return info;
    }
    int getInfoTypeForString(CvString const& key) const {
        if (key == "LEADER_DECA" || key == "CIVILIZATION_SIREN" || key == "TECH_OTHER")
            return 0;
        if (key == "LEADER_OTHER" || key == "CIVILIZATION_OTHER")
            return 1;
        if (key == "OUT_OF_RANGE")
            return 2;
        return -1;
    }
} GC;
int ownerAssertions = 0;
#define FAssertMsg(test, message) do { if (!(test)) ++ownerAssertions; } while (0)
struct Record {
    int id;
    Record() : id(-1) {}
    bool read(CvXMLLoadUtility*);
};
struct TechPreferenceData : Record { int getTechType() const { return id; } };
struct EventPreferenceData : Record { int getEventType() const { return id; } };
struct UnitCombatPreferenceData : Record { int getUnitCombatType() const { return id; } };
struct UnitClassPreferenceData : Record { int getUnitClassType() const { return id; } };
struct UnitPreferenceData : Record { int getUnitType() const { return id; } };
'''
xml = r'''
char const* const tags[] = { "TechPreferences", "EventPreferences", "UnitCombatPreferences",
                            "UnitClassPreferences", "UnitPreferences" };
struct Xml {
    bool present[5], baseOK, skipOK;
    std::vector<int> rows[5];
    int list, row;
    bool eventOwnerTags;
    char const* leader;
    char const* civilization;
    int missingMandatory;
    Xml() : baseOK(true), skipOK(true), list(-1), row(-1), eventOwnerTags(false),
        leader(NULL), civilization(NULL), missingMandatory(0) {
        for (int i=0; i<5; ++i) present[i]=false;
    }
};
struct XmlIface {
    bool SetToChildByTagName(Xml* x, char const* tag) {
        assert(x->list == -1 && x->row == -1);
        for (int i=0; i<5; ++i) if (tag == std::string(tags[i]) && x->present[i]) {
            x->list=i; return true;
        }
        return false;
    }
    int GetNumChildren(Xml* x) { assert(x->list >= 0 && x->row == -1); return static_cast<int>(x->rows[x->list].size()); }
    bool SetToChild(Xml* x) {
        assert(x->list >= 0 && x->row == -1);
        if (x->rows[x->list].empty()) return false;
        x->row=0; return true;
    }
    bool NextSibling(Xml* x) {
        assert(x->list >= 0 && x->row >= 0);
        if (x->row+1 >= static_cast<int>(x->rows[x->list].size())) return false;
        ++x->row; return true;
    }
    bool SetToParent(Xml* x) {
        assert(x->list >= 0);
        if (x->row >= 0) x->row=-1;
        else x->list=-1;
        return true;
    }
};
struct DLL { XmlIface iface; XmlIface* getXMLIFace() { return &iface; } } dll;
DLL* gDLL=&dll;
class CvXMLLoadUtility {
public:
    Xml* xml;
    explicit CvXMLLoadUtility(Xml& x) : xml(&x) {}
    Xml* GetXML() { return xml; }
    bool SkipToNextVal() { return xml->skipOK; }
    bool GetChildXmlValByName(CvString& key, char const* tag, char const* defaultValue = NULL) {
        assert(xml->list == -1 && xml->row == -1);
        char const* value = NULL;
        if (std::strcmp(tag, xml->eventOwnerTags ? "Leader" : "LeaderType") == 0)
            value = xml->leader;
        if (std::strcmp(tag, xml->eventOwnerTags ? "Civilization" : "CivilizationType") == 0)
            value = xml->civilization;
        if (value == NULL && defaultValue == NULL)
            ++xml->missingMandatory;
        key = (value != NULL ? value : (defaultValue != NULL ? defaultValue : ""));
        return value != NULL;
    }
    int FindInInfoClass(CvString const& key) { return GC.getInfoTypeForString(key); }
    void SetInfoIDFromChildXmlVal(int& id, char const* tag) {
        CvString key;
        GetChildXmlValByName(key, tag, id == 0 ? NULL : "");
        if (!key.empty())
            id = FindInInfoClass(key);
    }
    static int const* map(CvTechPreferenceInfo const& x, int) { return x.m_aiVectorIndexMap; }
    static int const* map(CvEventPreferenceInfo const& x, int) { return x.m_aiVectorIndexMap; }
    static int const* map(CvUnitPreferenceInfo const& x, int k) {
        return k==2 ? x.m_aiVectorIndexMapForUnitCombats :
            (k==3 ? x.m_aiVectorIndexMapForUnitClasses : x.m_aiVectorIndexMapForUnits);
    }
    static size_t size(CvTechPreferenceInfo const& x, int) { return x.m_vTechPrefData.size(); }
    static size_t size(CvEventPreferenceInfo const& x, int) { return x.m_vEventPrefData.size(); }
    static size_t size(CvUnitPreferenceInfo const& x, int kind) {
        if (kind==2) return x.m_vUnitCombatPrefData.size();
        if (kind==3) return x.m_vUnitClassPrefData.size();
        return x.m_vUnitPrefData.size();
    }
};
bool CvInfoBase::read(CvXMLLoadUtility* p) { return p->xml->baseOK; }
bool Record::read(CvXMLLoadUtility* p) {
    Xml* x=p->xml;
    assert(x->list >= 0 && x->row >= 0);
    id=x->rows[x->list][x->row]; return true;
}
'''
checks = r'''
template<class Info>
int verifyOwners(bool eventOwnerTags) {
    Xml defaults;
    defaults.eventOwnerTags = eventOwnerTags;
    defaults.leader = "LEADER_DECA";
    defaults.civilization = "CIVILIZATION_SIREN";
    CvXMLLoadUtility defaultLoader(defaults);
    Info initial;
    assert(initial.read(&defaultLoader));
    assert(initial.getLeaderType() == 0 && initial.getCivilizationType() == 0);
    struct OwnerCase {
        char const* leader;
        char const* civilization;
        int expectedLeader;
        int expectedCivilization;
        int invalidCategoryCount;
    };
    OwnerCase const cases[] = {
        {NULL, NULL, 0, 0, 0},
        {"", "", 0, 0, 0},
        {"NONE", "NONE", -1, -1, 0},
        {"LEADER_OTHER", NULL, 1, 0, 0},
        {NULL, "CIVILIZATION_OTHER", 0, 1, 0},
        {"CIVILIZATION_SIREN", "LEADER_DECA", -1, -1, 2},
        {"TECH_OTHER", "TECH_OTHER", -1, -1, 2},
        {"OUT_OF_RANGE", "OUT_OF_RANGE", -1, -1, 2},
        {"UNREGISTERED", "UNREGISTERED", -1, -1, 0},
        {"LEADER_OTHER", "LEADER_DECA", 1, -1, 1}
    };
    int const count = sizeof(cases) / sizeof(cases[0]);
    for (int i = 0; i < count; ++i) {
        Xml child;
        child.eventOwnerTags = eventOwnerTags;
        child.leader = cases[i].leader;
        child.civilization = cases[i].civilization;
        CvXMLLoadUtility loader(child);
        Info clone(initial);
        int const previousAssertions = ownerAssertions;
        assert(clone.read(&loader));
        assert(clone.getLeaderType() == cases[i].expectedLeader);
        assert(clone.getCivilizationType() == cases[i].expectedCivilization);
        assert(child.missingMandatory == 0);
        assert(child.list == -1 && child.row == -1);
        assert(ownerAssertions - previousAssertions == cases[i].invalidCategoryCount);
        assert(initial.getLeaderType() == 0 && initial.getCivilizationType() == 0);
    }
    return count;
}

struct Infos {
    CvTechPreferenceInfo tech;
    CvEventPreferenceInfo event;
    CvUnitPreferenceInfo unit;
    void read(Xml& x) {
        CvXMLLoadUtility loader(x);
        assert(tech.read(&loader) == x.baseOK);
        assert(event.read(&loader) == x.baseOK);
        assert(unit.read(&loader) == x.baseOK);
        assert(x.list == -1 && x.row == -1);
    }
    int const* map(int kind) const {
        if(kind==0) return CvXMLLoadUtility::map(tech,kind);
        if(kind==1) return CvXMLLoadUtility::map(event,kind);
        return CvXMLLoadUtility::map(unit,kind);
    }
    int index(int kind, int id) const {
        if (kind==0) return tech.getTechPreferenceIndex(id);
        if (kind==1) return event.getEventPreferenceIndex(id);
        if (kind==2) return unit.getUnitCombatPreferenceIndex(id);
        if (kind==3) return unit.getUnitClassPreferenceIndex(id);
        return unit.getUnitPreferenceIndex(id);
    }
    int value(int kind, int pos) const {
        if (kind==0) return tech.getTechPreference(pos).id;
        if (kind==1) return event.getEventPreference(pos).id;
        if (kind==2) return unit.getUnitCombatPreference(pos).id;
        if (kind==3) return unit.getUnitClassPreference(pos).id;
        return unit.getUnitPreference(pos).id;
    }
    size_t size(int kind) const {
        if (kind==0) return CvXMLLoadUtility::size(tech,kind);
        if (kind==1) return CvXMLLoadUtility::size(event,kind);
        return CvXMLLoadUtility::size(unit,kind);
    }
    void verify(std::vector<int> const expected[5]) const {
        for (int kind=0; kind<5; ++kind) {
            assert(size(kind) == expected[kind].size());
            for (int id=0; id<GC.count; ++id) {
                int last=-1;
                for (size_t i=0; i<expected[kind].size(); ++i)
                    if (expected[kind][i] == id) last=static_cast<int>(i);
                assert(index(kind,id) == last);
                if (last >= 0) assert(value(kind,last) == id);
            }
        }
    }
};
int main() {
    int const ownerCases = verifyOwners<CvTechPreferenceInfo>(false) +
        verifyOwners<CvEventPreferenceInfo>(true) + verifyOwners<CvUnitPreferenceInfo>(false);
    std::cout << ownerCases << " typed optional owner cases passed\n";
    int sequences=0;
    for (int count=1; count<=5; ++count)
    for (int length=1; length<=6; ++length)
    for (int mask=0; mask<32; ++mask) {
        GC.count=count;
        Infos infos;
        std::vector<int> expected[5];
        Xml populated;
        for (int k=0; k<5; ++k) {
            populated.present[k]=true;
            for (int i=0; i<length; ++i) {
                int id=(i+k)%count;
                populated.rows[k].push_back(id);
                expected[k].push_back(id);
            }
            populated.rows[k].push_back(-1); // NONE records remain skipped.
        }
        infos.read(populated); infos.verify(expected);
        Xml omitted; infos.read(omitted); infos.verify(expected);
        Xml baseFailure; baseFailure.baseOK=false;
        infos.read(baseFailure); infos.verify(expected);
        Xml skipped;
        skipped.skipOK=false;
        for (int k=0; k<5; ++k) skipped.present[k]=true;
        infos.read(skipped); infos.verify(expected);
        Xml empty;
        for (int k=0; k<5; ++k) if (mask & (1<<k)) {
            empty.present[k]=true; expected[k].clear();
        }
        infos.read(empty); infos.verify(expected);
        // Refill the lists that were emptied; omitted lists remain untouched.
        for (int k=0; k<5; ++k) if (mask & (1<<k)) {
            empty.rows[k].push_back(count-1);
            expected[k].push_back(count-1);
        }
        infos.read(empty); infos.verify(expected);
        ++sequences;
    }
    int copies=0;
    for(int count=1;count<=5;++count) for(int mask=0;mask<32;++mask) {
        GC.count=count;
        Infos* original=new Infos;
        Xml data;
        std::vector<int> expected[5];
        for(int k=0;k<5;++k) if(mask&(1<<k)) {
            data.present[k]=true;
            for(int j=0;j<count+2;++j) {
                data.rows[k].push_back((j+k)%count);
                expected[k].push_back((j+k)%count);
            }
        }
        original->read(data);original->verify(expected);
        Infos copy(*original);copy.verify(expected);
        assert(unsupportedBaseCopies == 0);
        assert(!copy.tech.m_bGraphicalOnly && !copy.event.m_bGraphicalOnly && !copy.unit.m_bGraphicalOnly);
        for(int k=0;k<5;++k) {
            if(original->map(k)) assert(copy.map(k)!=original->map(k));
            else assert(copy.map(k)==NULL);
        }
        Infos chain(copy);chain.verify(expected);
        assert(unsupportedBaseCopies == 0);
        delete original;
        copy.verify(expected);chain.verify(expected);
        Xml empty;
        std::vector<int> cleared[5];
        for(int k=0;k<5;++k)empty.present[k]=true;
        copy.read(empty);copy.verify(cleared);chain.verify(expected);
        ++copies;
    }
    assert(copies==160);
    std::cout << copies << " default-copy ownership sequences passed\n";
    assert(sequences==960);
    std::cout << sequences << " repeated-load sequences passed\n";
}
'''
with tempfile.TemporaryDirectory() as directory_name:
    p = Path(directory_name)
    source = prefix + '\n'.join(classes) + xml + helpers + '\n'.join(implementations) + checks
    boundary = 'if (pXML->GetChildXmlValByName(szType, szTag, "") && !szType.empty())'
    untyped = 'iOwner = findPreferenceInfoID<EnumType>(szType, iCandidate, iInfoCount);'
    assert boundary in source and untyped in source
    variants = [
        ('positive', source, None),
        ('mandatory omission', source.replace(boundary,
            'if (pXML->GetChildXmlValByName(szType, szTag, iOwner == 0 ? NULL : "") && !szType.empty())'),
            'child.missingMandatory == 0'),
        ('untyped owner', source.replace(untyped, 'iOwner = iCandidate; (void)iInfoCount;'),
            'clone.getLeaderType() == cases[i].expectedLeader'),
    ]
    for name, body, expected in variants:
        (p / 'check.cpp').write_text(body)
        subprocess.run(['g++', '-std=c++03', '-fno-exceptions', '-Wall', '-Wextra', '-Werror', '-pedantic',
                        '-fsanitize=address,undefined', '-g', str(p / 'check.cpp'), '-o', str(p / 'check')], check=True)
        run = subprocess.run([str(p / 'check')], capture_output=True, text=True,
            env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0', UBSAN_OPTIONS='halt_on_error=1'))
        if expected is None:
            assert run.returncode == 0, run.stderr
            print(run.stdout.strip())
        else:
            assert run.returncode != 0 and expected in run.stderr, run.stderr
            print('Negative control detected: ' + name)
