#!/usr/bin/env python3
"""Exercise the actual partner XML readers with a bounded XML/registry stand-in."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def extract(src, marker):
    start = src.index(marker)
    brace = src.index('{', start)
    depth = 0
    for i in range(brace, len(src)):
        if src[i] == '{':
            depth += 1
        elif src[i] == '}':
            depth -= 1
            if depth == 0:
                return src[start:i + 1]
    raise ValueError(marker)


PRELUDE = r'''
#include <algorithm>
#include <cassert>
#include <cstddef>
#include <iostream>
#include <string>
#include <vector>
typedef char TCHAR;
typedef std::string CvString;
int diagnostics = 0;
int genericBadWrites = 0;
// Debug AdvCiv assertions are bare compound statements.
#define FAssertMsg(b, msg) { if (!(b)) ++diagnostics; }
struct Node {
    Node(char const* tag_, char const* text_ = "") : tag(tag_), text(text_) {}
    std::string tag, text;
    std::vector<Node> children;
};
struct FXml {
    explicit FXml(Node const& a) : root(&a), node(&a) {}
    Node const* const root;
    Node const* node;
    std::vector<Node const*> parents;
    std::vector<size_t> indices;
};
struct CvDLLXmlIFaceBase {
    bool moveToChild(FXml* p, size_t i) {
        if (i >= p->node->children.size()) return false;
        p->parents.push_back(p->node);
        p->indices.push_back(i);
        p->node = &p->node->children[i];
        return true;
    }
    bool SetToChildByTagName(FXml* p, char const* tag) {
        for (size_t i = 0; i < p->node->children.size(); ++i)
            if (p->node->children[i].tag == tag) return moveToChild(p, i);
        return false;
    }
    int NumOfChildrenByTagName(FXml* p, char const* tag) {
        int count = 0;
        for (size_t i = 0; i < p->node->children.size(); ++i)
            if (p->node->children[i].tag == tag) ++count;
        return count;
    }
    bool SetToChild(FXml* p) { return moveToChild(p, 0); }
    bool SetToParent(FXml* p) {
        if (p->parents.empty()) return false;
        p->node = p->parents.back();
        p->parents.pop_back();
        p->indices.pop_back();
        return true;
    }
    bool NextSibling(FXml* p) {
        if (p->parents.empty()) return false;
        size_t const i = p->indices.back() + 1;
        if (i >= p->parents.back()->children.size()) return false;
        p->indices.back() = i;
        p->node = &p->parents.back()->children[i];
        return true;
    }
};
struct DLL {
    CvDLLXmlIFaceBase parser;
    CvDLLXmlIFaceBase* getXMLIFace() { return &parser; }
} dll;
DLL* gDLL = &dll;
enum CivilizationTypes { NO_CIVILIZATION = -1, AMERICA, ENGLAND, FRANCE };
enum LeaderHeadTypes { NO_LEADER = -1, BARBARIAN, ALEXANDER, ELIZABETH, NAPOLEON };
struct Info {
    explicit Info(char const* type) : tag(type) {}
    char const* getType() const { return tag; }
    char const* tag;
};
struct Globals {
    int getNumCivilizationInfos() const { return 3; }
    int getNumLeaderHeadInfos() const { return 4; }
    Info getInfo(CivilizationTypes e) const {
        assert(e >= 0 && e < getNumCivilizationInfos());
        char const* const a[] = { "CIVILIZATION_AMERICA", "CIVILIZATION_ENGLAND", "CIVILIZATION_FRANCE" };
        return Info(a[e]);
    }
    Info getInfo(LeaderHeadTypes e) const {
        assert(e >= 0 && e < getNumLeaderHeadInfos());
        char const* const a[] = { "LEADER_BARBARIAN", "LEADER_ALEXANDER", "LEADER_ELIZABETH", "LEADER_NAPOLEON" };
        return Info(a[e]);
    }
    int getInfoTypeForString(char const* key, bool) const {
        for (int i = 0; i < getNumCivilizationInfos(); ++i)
            if (std::string(key) == getInfo(static_cast<CivilizationTypes>(i)).getType()) return i;
        for (int i = 0; i < getNumLeaderHeadInfos(); ++i)
            if (std::string(key) == getInfo(static_cast<LeaderHeadTypes>(i)).getType()) return i;
        if (std::string(key) == "TRAIT_AGGRESSIVE") return 1;
        if (std::string(key) == "TECH_FUTURE_TECH") return 102;
        return -1;
    }
} GC;
int const NUM_ATTITUDE_TYPES = 5;
int const NUM_DIPLOMACYPOWER_TYPES = 3;
struct CvXMLLoadUtility {
    explicit CvXMLLoadUtility(Node const& root) : xml(root) {}
    FXml xml;
    FXml* GetXML() { return &xml; }
    bool SkipToNextVal() {
        while (xml.node->tag == "#comment")
            if (!dll.parser.NextSibling(&xml)) return false;
        return true;
    }
    bool GetXmlVal(CvString& out, char const* dflt) {
        out = dflt;
        if (!SkipToNextVal()) return false;
        out = xml.node->text;
        return true;
    }
    bool GetNextXmlVal(bool& out, bool dflt) {
        out = dflt;
        if (!dll.parser.NextSibling(&xml) || !SkipToNextVal()) return false;
        if (xml.node->text == "true" || xml.node->text == "1") out = true;
        else if (xml.node->text != "false" && xml.node->text != "0") return false;
        return true;
    }
    bool GetChildXmlValByName(CvString& out, char const* tag) {
        if (!dll.parser.SetToChildByTagName(&xml, tag)) return false;
        bool const ok = GetXmlVal(out, "");
        dll.parser.SetToParent(&xml);
        return ok;
    }
    void InitList(bool** out, int count, bool value) {
        assert(count > 0 && *out == NULL);
        *out = new bool[count];
        std::fill(*out, *out + count, value);
    }
    // Bounded stand-in for AdvCiv's untyped list handler. Count a proposed
    // out-of-range write instead of invoking UB in a negative control.
    void SetVariableListTagPair(bool** out, char const* tag, int count) {
        Node const& root = *xml.node;
        for (size_t i = 0; i < root.children.size(); ++i) {
            if (root.children[i].tag != tag) continue;
            std::vector<Node> const& rows = root.children[i].children;
            for (size_t j = 0; j < rows.size(); ++j) {
                std::vector<Node> const& fields = rows[j].children;
                std::vector<std::string> tokens;
                for (size_t k = 0; k < fields.size(); ++k)
                    if (fields[k].tag != "#comment") tokens.push_back(fields[k].text);
                if (tokens.empty()) continue;
                int const idx = GC.getInfoTypeForString(tokens[0].c_str(), true);
                if (idx < 0) continue;
                if (idx >= count) { ++genericBadWrites; continue; }
                bool const b = tokens.size() > 1 && (tokens[1] == "true" || tokens[1] == "1");
                if (b && !*out) InitList(out, count, false);
                if (*out) (*out)[idx] = b;
            }
        }
    }
    void SetStringList(CvString** out, int* count) {
        *count = static_cast<int>(xml.node->children.size());
        if (*count == 0) return;
        delete[] *out;
        *out = new CvString[*count];
        for (int i = 0; i < *count; ++i) (*out)[i] = xml.node->children[i].text;
    }
};
struct ResponseFields {
    ResponseFields() : m_pbCivilizationTypes(NULL), m_pbOtherCivilizationTypes(NULL), m_pbOtherNotCivilizationTypes(NULL),
        m_pbLeaderHeadTypes(NULL), m_pbOtherLeaderHeadTypes(NULL), m_pbOtherNotLeaderHeadTypes(NULL),
        m_pbAttitudeTypes(NULL), m_pbDiplomacyPowerTypes(NULL), m_paszDiplomacyText(NULL), m_iNumDiplomacyText(0) {}
    ~ResponseFields() {
        delete[] m_pbCivilizationTypes; delete[] m_pbOtherCivilizationTypes; delete[] m_pbOtherNotCivilizationTypes;
        delete[] m_pbLeaderHeadTypes; delete[] m_pbOtherLeaderHeadTypes; delete[] m_pbOtherNotLeaderHeadTypes;
        delete[] m_pbAttitudeTypes; delete[] m_pbDiplomacyPowerTypes; delete[] m_paszDiplomacyText;
    }
    bool *m_pbCivilizationTypes, *m_pbOtherCivilizationTypes, *m_pbOtherNotCivilizationTypes;
    bool *m_pbLeaderHeadTypes, *m_pbOtherLeaderHeadTypes, *m_pbOtherNotLeaderHeadTypes;
    bool *m_pbAttitudeTypes, *m_pbDiplomacyPowerTypes;
    CvString* m_paszDiplomacyText;
    int m_iNumDiplomacyText;
};
struct CvDiplomacyResponse : ResponseFields {
    bool read(CvXMLLoadUtility* pXML);
};
struct CvInfoBase { bool read(CvXMLLoadUtility*) { return true; } };
struct CvDiplomacyTextInfo : CvInfoBase {
    CvDiplomacyTextInfo() : m_pResponses(NULL) {}
    ~CvDiplomacyTextInfo() { delete[] m_pResponses; }
    void init(int n) { delete[] m_pResponses; m_pResponses = new ResponseFields[n]; }
    bool read(CvXMLLoadUtility* pXML);
    ResponseFields* m_pResponses;
};
'''

DRIVER = r'''
char const* const tags[] = { "OtherCivilizations", "OtherNotCivilizations", "OtherLeaders", "OtherNotLeaders" };
Node row(bool civ, char const* key, char const* value, bool withComments = false) {
    Node out(civ ? "Civilization" : "Leader");
    if (withComments) out.children.push_back(Node("#comment", "before key"));
    if (key != NULL) out.children.push_back(Node(civ ? "CivilizationType" : "LeaderType", key));
    if (withComments) out.children.push_back(Node("#comment", "before Boolean"));
    if (value != NULL) out.children.push_back(Node(civ ? "bCivilizationType" : "bLeaderType", value));
    return out;
}
Node response(int scenario) {
    Node top("Response");
    for (int k = 0; k < 4; ++k) {
        if (scenario == 0) continue; // absent list
        bool const civ = k < 2;
        char const* const valid = civ ? "CIVILIZATION_FRANCE" : "LEADER_NAPOLEON";
        char const* const alternate = civ ? "CIVILIZATION_AMERICA" : "LEADER_BARBARIAN";
        Node list(tags[k]);
        if (scenario == 2) list.children.push_back(Node("#comment", "only child"));
        if (scenario == 3) list.children.push_back(row(civ, valid, "false", true));
        if (scenario == 4 || scenario == 6) {
            list.children.push_back(row(civ, valid, k % 2 == 0 ? "true" : "1", true));
            list.children.push_back(row(civ, alternate, "1"));
            list.children.push_back(row(civ, alternate, "0")); // explicit false clears earlier valid pair
        }
        if (scenario == 5 || scenario == 6) {
            list.children.push_back(row(civ, "TRAIT_AGGRESSIVE", "true")); // aliases index 1
            list.children.push_back(row(civ, "TECH_FUTURE_TECH", "1")); // active OOB without helper guard
            list.children.push_back(row(civ, civ ? "LEADER_BARBARIAN" : "CIVILIZATION_AMERICA", "1"));
            list.children.push_back(row(civ, "UNKNOWN_KEY", "1"));
            list.children.push_back(row(civ, "NONE", "1"));
            list.children.push_back(row(civ, "", "1"));
            list.children.push_back(row(civ, alternate, NULL));
            list.children.push_back(row(civ, alternate, "bad boolean"));
            list.children.push_back(row(civ, NULL, NULL, true));
            list.children.push_back(Node("#comment", "trailing comment"));
        }
        // XANA: 12-07-2026 Keep unresolved positive partner filters restrictive (ChatGPT)
        if (scenario == 7 && k == 0)
            list.children.push_back(row(civ, "CIVILIZATION_REMOVED", "1"));
        if (scenario == 8 && k == 2) {
            list.children.push_back(row(civ, "LEADER_REMOVED", "1"));
            list.children.push_back(row(civ, valid, "1"));
            list.children.push_back(row(civ, valid, "0"));
        }
        if (scenario == 9 && (k == 1 || k == 3))
            list.children.push_back(row(civ, "UNKNOWN_KEY", "1"));
        if (scenario == 10) {
            list.children.push_back(row(civ, "UNKNOWN_KEY", "0"));
            list.children.push_back(row(civ, "NONE", "1"));
            list.children.push_back(row(civ, "", "1"));
        }
        if (scenario == 11) {
            list.children.push_back(row(civ, valid, "1"));
            list.children.push_back(row(civ, valid, NULL));
            list.children.push_back(row(civ, valid, "bad boolean"));
        }
        // XANA: 12-07-2026 Keep unresolved positive partner filters restrictive (ChatGPT)
        top.children.push_back(list);
    }
    Node text("DiplomacyText");
    text.children.push_back(Node("Text", "TXT_KEY_CONTROL"));
    top.children.push_back(text);
    return top;
}
void check(ResponseFields const& f, int scenario, bool original) {
    bool const* const ptrs[] = {f.m_pbOtherCivilizationTypes, f.m_pbOtherNotCivilizationTypes,
        f.m_pbOtherLeaderHeadTypes, f.m_pbOtherNotLeaderHeadTypes};
    for (int i = 0; i < 4; ++i) {
        if (original && (scenario == 5 || scenario == 6)) {
            assert(ptrs[i] != NULL && ptrs[i][1]);
            continue;
        }
        // XANA: 12-07-2026 Keep unresolved positive partner filters restrictive (ChatGPT)
        bool const bExpectedBit = scenario == 4 || scenario == 6 || scenario == 11;
        bool const bClearedAllowList = scenario == 8 && i == 2;
        if (!bExpectedBit && !bClearedAllowList) { assert(ptrs[i] == NULL); continue; }
        int const count = i < 2 ? 3 : 4;
        assert(ptrs[i] != NULL);
        for (int j = 0; j < count; ++j) assert(ptrs[i][j] == (bExpectedBit && j == count - 1));
        // XANA: 12-07-2026 Keep unresolved positive partner filters restrictive (ChatGPT)
    }
    // XANA: 12-07-2026 Keep unresolved positive partner filters restrictive (ChatGPT)
    if (!original && (scenario == 5 || scenario == 7 || scenario == 8)) {
        assert(f.m_iNumDiplomacyText == 0);
        return;
    }
    // XANA: 12-07-2026 Keep unresolved positive partner filters restrictive (ChatGPT)
    assert(f.m_iNumDiplomacyText == 1 && f.m_paszDiplomacyText[0] == "TXT_KEY_CONTROL");
}
int main(int argc, char**) {
    bool const original = argc > 1;
    // XANA: 12-07-2026 Keep unresolved positive partner filters restrictive (ChatGPT)
    int const scenarios = original ? 7 : 12;
    for (int i = 0; i < scenarios; ++i) {
    // XANA: 12-07-2026 Keep unresolved positive partner filters restrictive (ChatGPT)
        Node const row = response(i);
        CvXMLLoadUtility activeXML(row);
        CvDiplomacyResponse active;
        assert(active.read(&activeXML));
        check(active, i, original);
        assert(activeXML.xml.node == &row && activeXML.xml.parents.empty());
        Node outer("DiplomacyTextInfo");
        outer.children.push_back(Node("Type", "COMMENT"));
        Node wrappers("Responses");
        wrappers.children.push_back(row);
        wrappers.children.push_back(response(4));
        outer.children.push_back(wrappers);
        CvXMLLoadUtility legacyXML(outer);
        CvDiplomacyTextInfo legacy;
        assert(legacy.read(&legacyXML));
        check(legacy.m_pResponses[0], i, original);
        check(legacy.m_pResponses[1], 4, false);
        assert(legacyXML.xml.node == &outer && legacyXML.xml.parents.empty());
    }
    if (original) {
        assert(genericBadWrites == 16);
        std::cout << "Original readers alias wrong-category keys and attempt 16 out-of-range writes in the bounded stand-in.\n";
    }
    else {
        assert(genericBadWrites == 0 && diagnostics > 0);
        std::cout << "Partner DLL readers passed " << 2 * scenarios <<
            " C++03 XML/registry cases (active and legacy).\n";
    }
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[2] / 'CvGameCoreDLL')
    p.add_argument('--expect-original', action='store_true', help='Reproduce the issue on both original read bodies against a bounded generic parser stand-in')
    p.add_argument('--cxx', default=os.environ.get('CXX', 'g++'))
    p.add_argument('--sanitize', default='address,undefined')
    opts = p.parse_args()
    active = extract((opts.source / 'CvInfo_Civilization.cpp').read_text(), 'bool CvDiplomacyResponse::read(CvXMLLoadUtility* pXML)')
    legacy = extract((opts.source / 'CvInfo_Misc.cpp').read_text(), 'bool CvDiplomacyTextInfo::read(CvXMLLoadUtility* pXML)')
    code = PRELUDE
    if not opts.expect_original:
        code += '\n' + (opts.source / 'PartnerDiplomacyFilters.h').read_text()
    code += '\n' + active + '\n' + legacy + '\n' + DRIVER
    env = os.environ.copy()
    env.setdefault('ASAN_OPTIONS', 'detect_leaks=0')
    with tempfile.TemporaryDirectory(prefix='advciv-partner-diplomacy-') as tmp:
        src = Path(tmp) / 'check.cpp'
        exe = Path(tmp) / 'check'
        src.write_text(code)
        flags = ['-fsanitize=' + opts.sanitize, '-fno-sanitize-recover=all'] if opts.sanitize else []
        subprocess.run([opts.cxx, '-std=c++03', '-pedantic-errors', '-fno-exceptions', '-Wall', '-Wextra', '-Werror', '-no-pie'] + flags + [str(src), '-o', str(exe)], check=True)
        subprocess.run([str(exe)] + (['original'] if opts.expect_original else []), env=env, check=True)


if __name__ == '__main__':
    main()
