# XANA: 12-07-2026 Exercise leader gender XML loading (ChatGPT)
"""Exercise gender-specific statements from the leader XML reader."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "CvGameCoreDLL"
MARKER = "// XANA: 10-25-2025 Gender Specific Diplomacy"
GENDER_TAGS = ("Gender", "FavoriteGender", "HateGender")
NUMBER_TAGS = tuple(
    f"i{preference}GenderAttitude{suffix}"
    for preference in ("Favorite", "Hate")
    for suffix in ("Change", "Divisor", "ChangeLimit")
)


def method(source, signature):
    start = source.index(signature)
    return source[start:source.index("\n}", start) + 2]


def extract_reader(path):
    source = path.read_text()
    fields = [
        block for block in method(source, "bool CvLeaderHeadInfo::read(").split(MARKER)[1::2]
        if "Gender" in block
    ]
    assert len(fields) == 3
    assert all(sum(block.count(f'"{tag}"') for block in fields) == 1
               for tag in GENDER_TAGS + NUMBER_TAGS)
    helpers = ""
    if "readLeaderGender" in source:
        start = source.index("namespace\n{\n\tGenderTypes readLeaderGender")
        helpers = source[start:source.index("\n}", start) + 2]
    return "\n".join((
        helpers,
        "void CvLeaderHeadInfo::readGenderFields(CvXMLLoadUtility* pXML) {",
        "m_pXML = pXML;",
        *fields,
        "}",
        method(source, "void CvLeaderHeadInfo::GetChildXmlValByName(int&"),
    ))


FIXTURE = r'''
#include <cassert>
#include <climits>
#include <cstdlib>
#include <iostream>
#include <string>

typedef char TCHAR;
typedef int GenderTypes;
const int NO_GENDER = -1;
const int MIN_INT = INT_MIN;
int diagnostics = 0;
#define FAssertMsg(condition, message) do { if (!(condition)) ++diagnostics; } while (0)
#define FErrorMsg(message) do { ++diagnostics; } while (0)

struct CvString : std::string {
    bool IsEmpty() const { return empty(); }
    operator char const*() const { return c_str(); }
};

struct XmlNode {
    std::string name;
    std::string text;
    bool active;
};

struct XmlInterface {
    bool SetToChildByTagName(XmlNode* node, TCHAR const* name) {
        assert(!node->active);
        return node->active = (node->name == name);
    }
    void SetToParent(XmlNode* node) {
        assert(node->active);
        node->active = false;
    }
    bool GetLastNodeValue(XmlNode* node, std::string& result) {
        assert(node->active);
        result = node->text;
        return true;
    }
    int GetLastNodeTextSize(XmlNode* node) {
        assert(node->active);
        return static_cast<int>(node->text.size());
    }
    bool GetLastNodeValue(XmlNode* node, int* result) {
        assert(node->active);
        char* end = NULL;
        long value = std::strtol(node->text.c_str(), &end, 10);
        if (*end != '\0' || value < INT_MIN || value > INT_MAX)
            return false;
        *result = static_cast<int>(value);
        return true;
    }
};

struct Dll {
    XmlInterface xml;
    XmlInterface* getXMLIFace() { return &xml; }
} dll;
Dll* gDLL = &dll;
void assignDefault(std::string& result, char const* value) {
    result = value == NULL ? "" : value;
}
void assignDefault(int& result, int value) { result = value; }

struct Info {
    char const* type;
    char const* getType() const { return type; }
};
struct Globals {
    int count;
    Info infos[2];
    int getNumGenderInfos() const { return count; }
    Info const& getInfo(GenderTypes gender) const {
        assert(gender >= 0 && gender < count);
        return infos[gender];
    }
} GC = { 2, { { "GENDER_MALE" }, { "GENDER_FEMALE" } } };

struct CvXMLLoadUtility {
    struct Data { bool bAssertMandatory; };
    Data* m;
    XmlNode* m_pFXml;
    std::string szAssertMsg;
    bool SkipToNextVal() { return true; }
    bool GetChildXmlValByName(std::string&, TCHAR const*, char const*);
    bool GetChildXmlValByName(int*, TCHAR const*, int);
    void SetGlobalTypeFromChildXmlVal(int&, TCHAR const*, bool);
    void SetInfoIDFromChildXmlVal(GenderTypes& result, TCHAR const* name) {
        SetGlobalTypeFromChildXmlVal(result, name, true);
        FAssertMsg(result >= NO_GENDER && result < GC.count, "Enum bounds");
    }
    static int FindInInfoClass(TCHAR const* name) {
        std::string value(name);
        if (value == "GENDER_MALE") return 0;
        if (value == "GENDER_FEMALE" || value == "TECH_MEDITATION") return 1;
        if (value == "TECH_RAILROAD") return 80;
        FAssertMsg(value == "NONE", "Unknown type");
        return -1;
    }
    static int getGlobalEnumFromString(TCHAR const* name) {
        return FindInInfoClass(name);
    }
};

struct CvLeaderHeadInfo {
    GenderTypes m_eGender, m_eFavoriteGender, m_eHateGender;
    int m_iFavoriteGenderAttitudeChange, m_iFavoriteGenderAttitudeDivisor;
    int m_iFavoriteGenderAttitudeChangeLimit, m_iHateGenderAttitudeChange;
    int m_iHateGenderAttitudeDivisor, m_iHateGenderAttitudeChangeLimit;
    static CvXMLLoadUtility* m_pXML;
    void readGenderFields(CvXMLLoadUtility*);
    static void GetChildXmlValByName(int&, TCHAR const*, int = MIN_INT);
};
CvXMLLoadUtility* CvLeaderHeadInfo::m_pXML = NULL;
'''

CHECKS = r'''
void apply(CvLeaderHeadInfo& leader, char const* tag, char const* value) {
    XmlNode node = { tag == NULL ? "" : tag, value == NULL ? "" : value, false };
    CvXMLLoadUtility::Data data = { true };
    CvXMLLoadUtility xml = { &data, &node, "Missing tag " };
    diagnostics = 0;
    leader.readGenderFields(&xml);
    assert(!node.active);
}

int checkTyped() {
    char const* tags[] = { "Gender", "FavoriteGender", "HateGender" };
    char const* values[] = { NULL, "", "NONE", "GENDER_MALE", "GENDER_FEMALE",
        "TECH_MEDITATION", "TECH_RAILROAD", "GENDER_UNKNOWN" };
    GenderTypes CvLeaderHeadInfo::* members[] = { &CvLeaderHeadInfo::m_eGender,
        &CvLeaderHeadInfo::m_eFavoriteGender, &CvLeaderHeadInfo::m_eHateGender };
    int count = 0;
    for (int tag = 0; tag < 3; ++tag) {
        for (GenderTypes old = NO_GENDER; old < 2; ++old) {
            for (int value = 0; value < 8; ++value) {
                CvLeaderHeadInfo leader = { old, old, old, 1, 1, 1, -1, -1, -1 };
                apply(leader, value == 0 ? NULL : tags[tag], values[value]);
                GenderTypes expected = value < 2 ? old : NO_GENDER;
                if (value == 3 || value == 4) expected = value - 3;
                if (leader.*members[tag] != expected && value == 5) {
                    std::cerr << "Foreign registry alias accepted for " << tags[tag] << '\n';
                    return 1;
                }
                assert(leader.*members[tag] == expected);
                assert(diagnostics == (value >= 5 ? 1 : 0));
                for (int field = 0; field < 3; ++field) {
                    if (field != tag) assert(leader.*members[field] == old);
                }
                ++count;
            }
        }
    }
    CvLeaderHeadInfo leader = { 0, 0, 0, 1, 1, 1, -1, -1, -1 };
    GC.count = 0;
    apply(leader, "Gender", "TECH_MEDITATION");
    assert(leader.m_eGender == NO_GENDER && diagnostics == 1);
    std::cout << count + 1 << " typed gender checks passed\n";
    return 0;
}

int checkOptional() {
    char const* tags[] = { "iFavoriteGenderAttitudeChange",
        "iFavoriteGenderAttitudeDivisor", "iFavoriteGenderAttitudeChangeLimit",
        "iHateGenderAttitudeChange", "iHateGenderAttitudeDivisor",
        "iHateGenderAttitudeChangeLimit" };
    int CvLeaderHeadInfo::* members[] = { &CvLeaderHeadInfo::m_iFavoriteGenderAttitudeChange,
        &CvLeaderHeadInfo::m_iFavoriteGenderAttitudeDivisor,
        &CvLeaderHeadInfo::m_iFavoriteGenderAttitudeChangeLimit,
        &CvLeaderHeadInfo::m_iHateGenderAttitudeChange,
        &CvLeaderHeadInfo::m_iHateGenderAttitudeDivisor,
        &CvLeaderHeadInfo::m_iHateGenderAttitudeChangeLimit };
    int const inherited[] = { 0, 12, -7, INT_MIN };
    char const* values[] = { NULL, "0", "-5", "17", "", "invalid" };
    int const expected[] = { 0, 0, -5, 17 };
    int count = 0;
    for (int old = 0; old < 4; ++old) {
        for (int tag = 0; tag < 6; ++tag) {
            for (int value = 0; value < 6; ++value) {
                int const prior = inherited[old];
                CvLeaderHeadInfo leader = { NO_GENDER, NO_GENDER, NO_GENDER,
                    prior, prior, prior, prior, prior, prior };
                apply(leader, value == 0 ? NULL : tags[tag], values[value]);
                if (value == 0 && diagnostics != 0) {
                    std::cerr << "Omitted optional attitude asserted\n";
                    return 2;
                }
                assert(diagnostics == (value >= 4 ? 1 : 0));
                for (int field = 0; field < 6; ++field) {
                    assert(leader.*members[field] ==
                        (field == tag && value >= 1 && value <= 3 ? expected[value] : prior));
                }
                ++count;
            }
        }
    }
    std::cout << count << " optional gender number checks passed\n";
    return 0;
}

int main(int argc, char** argv) {
    if (argc == 2) {
        if (std::string(argv[1]) == "typed") {
            CvLeaderHeadInfo leader = { -1, -1, -1, 1, 1, 1, -1, -1, -1 };
            apply(leader, "Gender", "TECH_MEDITATION");
            if (leader.m_eGender == 1) {
                std::cerr << "Foreign registry alias accepted\n";
                return 1;
            }
            return 0;
        }
        return checkOptional();
    }
    int result = checkTyped();
    return result != 0 ? result : checkOptional();
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--negative-control", type=Path)
    args = parser.parse_args()
    xml = (SOURCE / "CvXMLLoadUtilityGet.cpp").read_text()
    primitives = "\n".join(method(xml, signature) for signature in (
        "bool SafeGetLastNodeValue(FXml* pXml, std::string&",
        "template<class T> // advc: template\nbool SafeGetLastNodeValue",
        "bool CvXMLLoadUtility::GetChildXmlValByName(std::string&",
        "bool CvXMLLoadUtility::GetChildXmlValByName(int*",
        "void CvXMLLoadUtility::SetGlobalTypeFromChildXmlVal(",
    ))
    with tempfile.TemporaryDirectory() as temp:
        cpp = Path(temp) / "check.cpp"
        exe = Path(temp) / "check"
        command = [
            "g++", "-std=c++03", "-fno-exceptions", "-Wall", "-Wextra",
            "-Werror", "-pedantic", str(cpp), "-o", str(exe),
        ]

        def build(path, extra_flags):
            declarations = "\nusing std::string;\ntypedef XmlNode FXml;\n"
            cpp.write_text(FIXTURE + declarations + primitives + extract_reader(path) + CHECKS)
            subprocess.run(command + extra_flags, check=True)

        build(SOURCE / "CvInfo_Civilization.cpp",
              ["-fsanitize=undefined", "-fno-sanitize-recover=all"])
        subprocess.run([str(exe)], check=True)
        if args.negative_control:
            build(args.negative_control, [])
            for mode, code, message in (
                ("typed", 1, "Foreign registry alias accepted"),
                ("optional", 2, "Omitted optional attitude asserted"),
            ):
                result = subprocess.run([str(exe), mode], text=True, capture_output=True)
                assert result.returncode == code and message in result.stderr, result.stderr
                print(f"Prior reader reproduced: {message}")


if __name__ == "__main__":
    main()

# XANA: 12-07-2026 Exercise leader gender XML loading (ChatGPT)
