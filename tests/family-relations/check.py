"""Exercise extracted family readers and player cache under C++03 XML stubs.

The named XML readers, legacy tag-pair iterator and global lookup dispatch are
from the checkout. Only the Firaxis XML interface, registry and unrelated game
state are stand-ins. This does not replace native DLL or live XML validation.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

MARK = "// XANA: 03-28-2026 Leader-to-Leader Relationships"
CODE_TOKEN = re.compile(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[{}]', re.S)


def section(text, start, end):
    first = text.index(start)
    return text[first:text.index(end, first + len(start))]


def method(text, signature):
    start = text.index(signature)
    depth = 0
    for m in CODE_TOKEN.finditer(text, start):
        token = m.group()
        if token == "{":
            depth += 1
        elif token == "}":
            depth -= 1
            if depth == 0:
                return text[start:m.end()]
    raise ValueError("Unterminated C++ body: " + signature)


STUB = r'''
#include <algorithm>
#include <cassert>
#include <cerrno>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <utility>
#include <vector>

typedef char TCHAR;
#define MIN_INT INT_MIN
#define MAX_INT INT_MAX
#define FAssertBounds(a,b,c) assert((c)>=(a)&&(c)<(b))
static int errors=0, assertions=0, rangeAssertions=0;
#define FAssert(x) ((void)((x)?0:++rangeAssertions))
#define FAssertMsg(x,s) ((void)((x)?0:++assertions))
#define FErrorMsg(s) ((void)++errors)
#define _tcscmp std::strcmp

class CvString : public std::string {
public:
    CvString() {}
    CvString(char const* str) : std::string(str) {}
    operator char const*() const { return c_str(); }
    bool IsEmpty() const { return empty(); }
    char const* GetCString() const { return c_str(); }
};

// Permit the out-of-bounds runtime IDs in negative controls without invoking
// compiler-dependent behavior from a cast outside an enum's representable range.
enum LeaderHeadTypes { NO_LEADER=-1, L0, L1, L2, STUB_LEADER_MAX=32767 };
enum RelationTypes { NO_RELATION=-1, R0, R1, STUB_RELATION_MAX=32767 };
enum RelationshipTypes { NO_RELATIONSHIP=-1, X0, X1, STUB_RELATIONSHIP_MAX=32767 };
template<class T> struct enum_traits { static bool const is_enum = true; };

struct Node {
    std::string tag, value;
    std::vector<Node> children;
    explicit Node(char const* k, char const* v = "") : tag(k), value(v) {}
    Node& add(Node const& n) { children.push_back(n); return children.back(); }
};
struct FXml {
    Node document;
    std::vector<size_t> path;
    explicit FXml(Node const& n) : document(n) {}
    Node const& atDepth(size_t depth) const {
        Node const* node=&document;
        for (size_t i=0; i<depth; i++) node=&node->children[path[i]];
        return *node;
    }
    Node const& current() const { return atDepth(path.size()); }
};
class CvDLLXmlIFaceBase {
public:
    bool SetToChildByTagName(FXml* xml, char const* tag) {
        Node const& parent=xml->current();
        for (size_t i=0; i<parent.children.size(); i++) {
            if (parent.children[i].tag==tag) {
                xml->path.push_back(i);
                return true;
            }
        }
        return false;
    }
    bool SetToChild(FXml* xml) {
        if (xml->current().children.empty()) return false;
        xml->path.push_back(0);
        return true;
    }
    bool SetToParent(FXml* xml) {
        if (xml->path.empty()) return false;
        xml->path.pop_back();
        return true;
    }
    bool NextSibling(FXml* xml) {
        if (xml->path.empty()) return false;
        Node const& parent=xml->atDepth(xml->path.size()-1);
        if (xml->path.back()+1 >= parent.children.size()) return false;
        ++xml->path.back();
        return true;
    }
    int GetNumChildren(FXml* xml) const { return static_cast<int>(xml->current().children.size()); }
    bool IsLastLocatedNodeCommentNode(FXml* xml) const { return xml->current().tag=="#comment"; }
    int GetLastNodeTextSize(FXml* xml) const { return static_cast<int>(xml->current().value.size()); }
    bool GetLastNodeValue(FXml* xml, std::string& value) const {
        value=xml->current().value;
        return true;
    }
    bool GetLastNodeValue(FXml* xml, char* value) const {
        assert(xml->current().value.size()<256);
        std::strcpy(value, xml->current().value.c_str());
        return true;
    }
    bool GetLastNodeValue(FXml* xml, int* value) const {
        const char* first=xml->current().value.c_str();
        char* end=NULL;
        errno=0;
        long const result=std::strtol(first,&end,10);
        if (!*first || *end || errno==ERANGE || end==first ||
            result<INT_MIN || result>INT_MAX) return false;
        *value=static_cast<int>(result);
        return true;
    }
};
struct StubDLL {
    CvDLLXmlIFaceBase iface;
    CvDLLXmlIFaceBase* getXMLIFace() { return &iface; }
} dll;
static StubDLL* gDLL=&dll;
static std::string const szAssertMsg("Missing required field: ");

class CvXMLLoadUtility {
    FXml cursor;
    FXml* m_pFXml;
    struct Data { bool bAssertMandatory; } data;
    Data* m;
public:
    explicit CvXMLLoadUtility(Node const& root) : cursor(root), m_pFXml(&cursor), m(&data) {
        m->bAssertMandatory=true;
    }
    FXml* GetXML() { return m_pFXml; }
    bool SkipToNextVal();
    bool GetChildXmlValByName(int*, TCHAR const*, int = MIN_INT);
    bool GetChildXmlValByName(std::string&, TCHAR const*, char const* = NULL);
    bool GetChildXmlVal(std::string&, char const* = NULL);
    bool GetChildXmlVal(char*, char const* = NULL);
    bool GetNextXmlVal(std::string&, char const* = NULL);
    bool GetNextXmlVal(char*, char const* = NULL);
    bool GetNextXmlVal(RelationTypes& value) {
        // The exact legacy iterator uses the char-buffer overload for enum
        // specializations. Its non-enum branch is unreachable here.
        value=NO_RELATION; return false;
    }
    bool GetXmlVal(std::string&, char const* = NULL);
    static int getGlobalEnumFromString(TCHAR const*);
    static int FindInInfoClass(TCHAR const*, bool = false);
    static void handleUnknownTypeString(TCHAR const*);
    static void errorMessage(TCHAR const*) { ++errors; }
    void SetGlobalTypeFromChildXmlVal(int&, TCHAR const*, bool = false);
    void SetInfoIDFromChildXmlVal(LeaderHeadTypes& result, TCHAR const* tag) {
        int id=static_cast<int>(result);
        SetGlobalTypeFromChildXmlVal(id, tag, true);
        result=static_cast<LeaderHeadTypes>(id);
        FAssertMsg(result>=NO_LEADER && result<=L2,"Out of range leader");
    }
    __ITERATOR_CLASSES__
};
class CvInfoBase {
    TCHAR const* type;
public:
    CvInfoBase() : type(NULL) {}
    bool read(CvXMLLoadUtility*) { return true; }
    TCHAR const* getType() const { return type; }
    void setFixtureType(TCHAR const* value) { type=value; }
};
__CLASSES__
struct Globals {
    CvInfoBase leaders[3];
    CvRelationInfo relations[2];
    std::vector<CvRelationshipInfo> relationships;
    Globals() {
        leaders[0].setFixtureType("LEADER_A"); leaders[1].setFixtureType("LEADER_B");
        leaders[2].setFixtureType("LEADER_C");
        relations[0].setFixtureType("RELATION_A"); relations[1].setFixtureType("RELATION_B");
    }
    int getNumLeaderHeadInfos() const { return 3; }
    int getNumRelationInfos() const { return 2; }
    int getNumRelationshipInfos() const { return static_cast<int>(relationships.size()); }
    CvInfoBase const& getInfo(LeaderHeadTypes n) const {
        assert(n>=0 && n<getNumLeaderHeadInfos()); return leaders[n];
    }
    CvRelationInfo const& getInfo(RelationTypes n) const {
        assert(n>=0 && n<getNumRelationInfos()); return relations[n];
    }
    CvRelationshipInfo const& getInfo(RelationshipTypes n) const { return relationships[n]; }
    int getInfoTypeForString(char const* tag, bool = false) const {
        for (int i=0; i<getNumLeaderHeadInfos(); ++i)
            if (!std::strcmp(tag,leaders[i].getType())) return i;
        for (int i=0; i<getNumRelationInfos(); ++i)
            if (!std::strcmp(tag,relations[i].getType())) return i;
        if (!std::strcmp(tag,"UNRELATED_ALIAS")) return 1;
        if (!std::strcmp(tag,"UNRELATED_OUTSIDE")) return 9;
        return -1;
    }
    int getTypesEnum(char const* tag, bool) const { return std::strcmp(tag,"GLOBAL_ALIAS")?-1:1; }
    CvString getCurrentXMLFile() const { return CvString("fixture"); }
} GC;

// libstdc++'s std::make_pair can ODR-use this inline-initialized constant.
int const CvXMLLoadUtility::XMLTagPairIteratorBase::iNO_KEY;
__XML_IMPLEMENTATIONS__
__RANGE__
__IMPLEMENTATIONS__
#define FOR_EACH_ENUM(E) for(RelationshipTypes eLoopRelationship=X0; \
    eLoopRelationship<GC.getNumRelationshipInfos(); \
    eLoopRelationship=static_cast<RelationshipTypes>(static_cast<int>(eLoopRelationship)+1))
class CvPlayer {
public:
    RelationshipTypes m_eRelationship;
    LeaderHeadTypes m_ePersonalityType;
    RelationshipTypes observedByAI;
    CvPlayer():m_eRelationship(NO_RELATIONSHIP),m_ePersonalityType(NO_LEADER),
               observedByAI(NO_RELATIONSHIP) {}
    LeaderHeadTypes getPersonalityType() const { return m_ePersonalityType; }
    CvPlayer& AI() { return *this; }
    void AI_updatePersonality() {
        assert(getPersonalityType()!=NO_LEADER);
        observedByAI=m_eRelationship;
    }
    void initLeaderRelationship();
    void setPersonalityType(LeaderHeadTypes eNewValue);
};
__INIT__
__SETTER__
'''

DRIVER = r'''
static bool require(bool condition, char const* message) {
    if (!condition) std::fprintf(stderr,"%s\n",message);
    return condition;
}
static bool expect(CvRelationInfo const& info, int value, int expected) {
    int const before=value;
    info.updateLeaderRelationshipAttitude(value);
    if (value==expected) return true;
    std::fprintf(stderr,"Clamping %d got %d, expected %d\n",before,value,expected);
    return false;
}
static bool read(CvRelationInfo& info, Node const& doc) {
    CvXMLLoadUtility xml(doc);
    bool const ok=info.read(&xml);
    assert(xml.GetXML()->path.empty());
    return ok;
}
static bool read(CvRelationshipInfo& info, Node const& doc) {
    CvXMLLoadUtility xml(doc);
    bool const ok=info.read(&xml);
    assert(xml.GetXML()->path.empty());
    return ok;
}
static Node row(char const* key, char const* value, bool comments=false) {
    Node result("Entry");
    if (comments) result.add(Node("#comment"));
    if (key) result.add(Node("Key",key));
    if (comments) result.add(Node("#comment"));
    if (value) result.add(Node("Value",value));
    if (comments) result.add(Node("#comment"));
    return result;
}
static Node mapping(char const* leader) {
    Node root("RelationshipInfo");
    if (leader) root.add(Node("Leader",leader));
    return root;
}
static bool boundsExplicit() {
    // Preserve the historical short-storage control from the old fixture.
    assert(sizeof(short)==2 && sizeof(int)==4);
    short const oldMax=static_cast<short>(INT_MAX);
    short const oldMin=static_cast<short>(INT_MIN);
    assert(oldMax==-1 && oldMin==0);
    assert(range(5,0,oldMax)==-1 && rangeAssertions==1);
    rangeAssertions=0;
    CvRelationInfo relation;
    Node bound("RelationInfo");
    bound.add(Node("iMinimumNegativeFirstImpression","-8"));
    bound.add(Node("iMaximumNegativeFirstImpression","-2"));
    bound.add(Node("iMinimumPositiveFirstImpression","3"));
    bound.add(Node("iMaximumPositiveFirstImpression","7"));
    if (!read(relation,bound)) return false;
    if (!(expect(relation,-20,-8) && expect(relation,-1,-2) &&
        expect(relation,1,3) && expect(relation,20,7) && expect(relation,0,0))) return false;
    bound.children[0].value="-2147483648";
    bound.children[1].value="0";
    bound.children[2].value="40000";
    bound.children[3].value="50000";
    if (!read(relation,bound) || !expect(relation,INT_MIN,INT_MIN) || !expect(relation,2,40000)) return false;
    bound.children[3].value="39999";
    if (!require(!read(relation,bound),"Reversed range was accepted")) return false;
    for (size_t i=0;i<bound.children.size();++i) bound.children[i].value="0";
    return read(relation,bound) && expect(relation,-5,-5) && expect(relation,5,5) && rangeAssertions==0;
}
static bool omitted() {
    CvRelationInfo relation;
    Node doc("RelationInfo");
    if (!require(read(relation,doc),"An all-omitted relation should load")) return false;
    if (!require(errors==0 && assertions==0,"Missing optional lower bound emitted a required-field diagnostic")) return false;
    if (!(expect(relation,INT_MIN,INT_MIN) && expect(relation,-5,-5) &&
          expect(relation,0,0) && expect(relation,5,5) && expect(relation,INT_MAX,INT_MAX))) return false;
    doc.add(Node("iMaximumNegativeFirstImpression","-2"));
    if (!require(read(relation,doc),"An authored upper bound with omitted lower bound should load")) return false;
    if (!expect(relation,INT_MIN,INT_MIN) || !expect(relation,-1,-2) || errors || assertions) return false;
    doc.children[0].tag="iMinimumNegativeFirstImpression";
    doc.children[0].value="-12";
    if (!read(relation,doc) || !expect(relation,-20,-12)) return false;
    doc.children.clear();
    return read(relation,doc) && expect(relation,-20,-20) && errors==0 && assertions==0;
}
static bool badLower() {
    CvRelationInfo relation;
    Node doc("RelationInfo");
    doc.add(Node("iMinimumNegativeFirstImpression","-12"));
    if (!read(relation,doc) || !expect(relation,-20,-12)) return false;
    doc.children[0].value="not-an-integer";
    doc.add(Node("iMaximumNegativeFirstImpression","-2"));
    bool const ok=read(relation,doc);
    // Invalid integer input has a baseline parser diagnostic. The intended
    // optional fallback still supplies the full-width limit.
    return ok && expect(relation,INT_MIN,INT_MIN) && expect(relation,-1,-2) && assertions>0;
}
static bool validMappings() {
    CvRelationshipInfo a;
    Node doc=mapping("LEADER_A");
    Node& list=doc.add(Node("Relationships"));
    list.add(Node("#comment"));
    list.add(row("LEADER_B","RELATION_A",true));
    list.add(row("LEADER_B","RELATION_B"));
    list.add(row("NONE",NULL,true));
    list.add(row("LEADER_C","RELATION_A"));
    list.add(Node("#comment"));
    if (!read(a,doc) || a.getLeaderType()!=L0 || a.getRelation(L1)!=R1 ||
        a.getRelation(L2)!=R0 || a.getRelation(NO_LEADER)!=NO_RELATION ||
        a.getRelation(static_cast<LeaderHeadTypes>(3))!=NO_RELATION) return false;
    CvRelationshipInfo copy=a;
    doc.children[1].children.clear();
    doc.children[1].add(Node("#comment"));
    if (!read(a,doc) || a.getRelation(L1)!=NO_RELATION || copy.getRelation(L1)!=R1) return false;
    Node empty=mapping(NULL);
    if (!read(a,empty) || a.getLeaderType()!=NO_LEADER || a.getRelation(L1)!=NO_RELATION) return false;
    if (!read(a,mapping("NONE")) || a.getLeaderType()!=NO_LEADER || errors || assertions) return false;
    GC.relationships.push_back(copy);
    CvRelationshipInfo second;
    if (!read(second,mapping("LEADER_B"))) return false;
    GC.relationships.push_back(second);
    CvPlayer player; player.setPersonalityType(L0);
    if (player.m_eRelationship!=X0 || player.observedByAI!=X0) return false;
    player.setPersonalityType(L1);
    if (player.m_eRelationship!=X1 || player.observedByAI!=X1) return false;
    player.setPersonalityType(L2);
    if (player.m_eRelationship!=NO_RELATIONSHIP || player.observedByAI!=NO_RELATIONSHIP) return false;
    player.setPersonalityType(L0);
    // An absent personality is handled by reconstruction, not through the
    // public setter, whose baseline AI update needs a valid leader.
    player.m_ePersonalityType=NO_LEADER; player.initLeaderRelationship();
    if (player.m_eRelationship!=NO_RELATIONSHIP) return false;
    player.m_ePersonalityType=L0; player.initLeaderRelationship();
    if (player.m_eRelationship!=X0) return false;
    player.m_ePersonalityType=L2; player.initLeaderRelationship();
    return player.m_eRelationship==NO_RELATIONSHIP;
}
static bool malformed(char const* which) {
    CvRelationshipInfo info;
    Node previous=mapping("LEADER_A");
    previous.add(Node("Relationships")).add(row("LEADER_C","RELATION_B"));
    if (!read(info,previous) || info.getRelation(L2)!=R1) return false;
    Node doc=mapping(std::strcmp(which,"owner") ? "LEADER_A" : "RELATION_B");
    Node& list=doc.add(Node("Relationships"));
    if (!std::strcmp(which,"owner")) {
        bool const ok=read(info,doc);
        return require(!ok && info.getLeaderType()==NO_LEADER &&
            info.getRelation(L2)==NO_RELATION && errors+assertions>0,
            "A relation type became a valid relationship owner or stale state was retained");
    }
    list.add(row("LEADER_A","RELATION_A"));
    if (!std::strcmp(which,"key")) list.add(row("RELATION_B","RELATION_B",true));
    else if (!std::strcmp(which,"global")) list.add(row("GLOBAL_ALIAS","RELATION_B",true));
    else if (!std::strcmp(which,"value")) list.add(row("LEADER_B","LEADER_B",true));
    else if (!std::strcmp(which,"outside")) list.add(row("UNRELATED_OUTSIDE","RELATION_B",true));
    else if (!std::strcmp(which,"partial")) list.add(row("LEADER_B",NULL,true));
    else if (!std::strcmp(which,"empty")) list.add(row(NULL,NULL,true));
    else if (!std::strcmp(which,"unknown")) list.add(row("NOT_REGISTERED","RELATION_B",true));
    else return false;
    bool const ok=read(info,doc);
    if (!require(info.getRelation(L1)==NO_RELATION, "A malformed mapping assigned an unrelated relation")) return false;
    return require(!ok && info.getLeaderType()==NO_LEADER && info.getRelation(L0)==NO_RELATION &&
        info.getRelation(L2)==NO_RELATION && errors+assertions>0,
        "Malformed XML was not rejected and diagnosed without keeping partial state");
}
int main(int argc, char** argv) {
    assert(argc==2);
    char const* name=argv[1];
    bool result=false;
    if (!std::strcmp(name,"explicit")) result=boundsExplicit();
    else if (!std::strcmp(name,"omitted")) result=omitted();
    else if (!std::strcmp(name,"bad-lower")) result=badLower();
    else if (!std::strcmp(name,"valid-mapping")) result=validMappings();
    else result=malformed(name);
    if (!result) std::fprintf(stderr,"family relation case failed: %s\n",name);
    else std::printf("family relation case passed: %s\n",name);
    return result?0:1;
}
'''

CASES = ("explicit", "valid-mapping", "omitted", "bad-lower", "owner", "key",
         "global", "value", "outside", "partial", "empty", "unknown")


def make_code(root, range_fixture=None):
    cpp = root / "CvGameCoreDLL"
    player = (cpp / "CvPlayer.cpp").read_text()
    init = method(player, "void CvPlayer::initLeaderRelationship()")
    setter = method(player, "void CvPlayer::setPersonalityType(")
    assert "initLeaderRelationship();" in method(player, "void CvPlayer::read(")
    assert "m_eRelationship = NO_RELATIONSHIP;" in method(player, "void CvPlayer::reset(")
    get = (cpp / "CvXMLLoadUtilityGet.cpp").read_text()
    util = (cpp / "CvXMLLoadUtility.cpp").read_text()
    header = (cpp / "CvXMLLoadUtility.h").read_text()
    set_xml = (cpp / "CvXMLLoadUtilitySet.cpp").read_text()
    xml_impls = [
        method(get, "void assignDefault(std::string&"),
        method(get, "void assignDefault(char*"),
        "template<class T>\n" + method(get, "void assignDefault(T&"),
        method(get, "bool SafeGetLastNodeValue(FXml* pXml, std::string&"),
        "template<class T>\n" + method(get, "bool SafeGetLastNodeValue(FXml* pXml, T&"),
    ]
    xml_impls.extend(method(get, "bool CvXMLLoadUtility::" + signature) for signature in (
        "GetChildXmlValByName(int*", "GetChildXmlValByName(std::string&",
        "GetChildXmlVal(std::string&", "GetChildXmlVal(char*",
        "GetNextXmlVal(std::string&", "GetNextXmlVal(char*", "GetXmlVal(std::string&"))
    xml_impls.extend(method(util, signature) for signature in (
        "bool CvXMLLoadUtility::SkipToNextVal()", "int CvXMLLoadUtility::FindInInfoClass(",
        "int CvXMLLoadUtility::getGlobalEnumFromString(", "void CvXMLLoadUtility::handleUnknownTypeString("))
    xml_impls.append(method(get, "void CvXMLLoadUtility::SetGlobalTypeFromChildXmlVal("))
    xml_impls.append(section(set_xml, "void CvXMLLoadUtility::XMLTagPairIteratorBase::setToParent()", "// Explicit instantiations"))
    iterator = section(header, "class XMLTagPairIteratorBase", "/*\tadvc.enum: Load mapping")
    old_range = (range_fixture or root / "tests/family-relations/baseline-range.txt").read_text()
    return (STUB.replace("__RANGE__", old_range)
            .replace("__ITERATOR_CLASSES__", iterator)
            .replace("__XML_IMPLEMENTATIONS__", "\n".join(xml_impls))
            .replace("__CLASSES__", section((cpp / "CvInfo_Civilization.h").read_text(), MARK, MARK))
            .replace("__IMPLEMENTATIONS__", section((cpp / "CvInfo_Civilization.cpp").read_text(), MARK, MARK))
            .replace("__INIT__", init).replace("__SETTER__", setter) + DRIVER)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--range-fixture", type=Path)
    parser.add_argument("--case", choices=CASES, action="append")
    args = parser.parse_args()
    code = make_code(args.source, args.range_fixture)
    with tempfile.TemporaryDirectory(prefix="family-relations-") as tmp:
        source = Path(tmp) / "check.cpp"
        binary = Path(tmp) / "check"
        source.write_text(code)
        flags = (["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
                 if args.sanitize else [])
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++03", "-fno-exceptions",
                        "-Wall", "-Wextra", "-Werror", "-pedantic-errors"] +
                       flags + [str(source), "-o", str(binary)], check=True)
        env = os.environ.copy()
        if args.sanitize:
            env.setdefault("ASAN_OPTIONS", "detect_leaks=0")
            env.setdefault("UBSAN_OPTIONS", "halt_on_error=1")
        results = [subprocess.run([str(binary), case], env=env, cwd=tmp).returncode
                   for case in (args.case or CASES)]
        if any(results):
            raise SystemExit(1)
    print("C++03 family bounds, mapping and identity-cache checks passed")


if __name__ == "__main__":
    main()
