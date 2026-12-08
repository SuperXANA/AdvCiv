# XANA: 12-07-2026 Exercise leader gender XML loading (ChatGPT)
"""Exercise gender-specific statements from the leader XML reader."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET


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


# XANA: 12-08-2026 Check installed Gender loader assets (ChatGPT)
def check_installed_assets():
    loader = (SOURCE / "CvXMLLoadUtilitySet.cpp").read_text()
    call = re.search(r'LoadGlobalClassInfo\(GC\.m_paGenderInfo, "([^"]+)", "([^"]+)", "([^"]+)"', loader)
    assert call is not None
    file_root, directory, info_path = call.groups()
    assets = ROOT / "Assets/XML"
    installed = assets / directory / (file_root + ".xml")
    assert installed.is_file(), installed
    source = ROOT / "XML" / directory / installed.name
    root_name, *record_path = info_path.split("/")

    def read_records(path):
        root = ET.parse(path).getroot()
        namespace, name = root.tag[1:].split("}", 1)
        assert name == root_name and namespace.startswith("x-schema:"), path
        return namespace[len("x-schema:"):], root.findall("/".join(record_path), {"": namespace})

    schema_name, records = read_records(installed)
    _, source_records = read_records(source)

    def fields(rows):
        return [[(element.tag.rsplit("}", 1)[-1], element.text) for element in row] for row in rows]

    assert fields(records) == fields(source_records) == [
        [("Type", "GENDER_MALE"), ("Description", "TXT_KEY_GENDER_MALE")],
        [("Type", "GENDER_FEMALE"), ("Description", "TXT_KEY_GENDER_FEMALE")],
    ]
    declared = "{urn:schemas-microsoft-com:xml-data}"

    def schema_types(path):
        root = ET.parse(path).getroot()
        assert root.tag == declared + "Schema", path
        return {node.attrib["name"]: node for node in root.findall(declared + "ElementType")}

    table_types = schema_types(installed.with_name(schema_name))
    assert [node.attrib for node in table_types[root_name]] == [{"type": record_path[0]}]
    assert [node.attrib for node in table_types[record_path[0]]] == [
        {"type": record_path[1], "maxOccurs": "*"},
    ]
    assert [node.attrib for node in table_types[record_path[1]]] == [
        {"type": "Type"}, {"type": "Description"},
    ]
    for name in ("Type", "Description"):
        assert table_types[name].attrib["content"] == "textOnly"

    expected_fields = GENDER_TAGS + NUMBER_TAGS
    source_schema = ROOT / "XML/Civilizations/CIV4CivilizationsSchema.xml"
    civ_schema = assets / "Civilizations" / source_schema.name
    original_types = schema_types(source_schema)
    civ_types = schema_types(civ_schema)
    for name in expected_fields:
        assert civ_types[name].attrib == original_types[name].attrib, name
    source_fields = list(original_types["LeaderHeadInfo"])
    installed_fields = list(civ_types["LeaderHeadInfo"])
    for fields_in_order in (("ArtDefineTag", "Gender", "iWonderConstructRand"),
                            ("iDifferentReligionAttitudeChangeLimit", *NUMBER_TAGS,
                             "iBonusTradeAttitudeDivisor"),
                            ("FavoriteReligion", "FavoriteGender", "HateGender", "Traits")):
        for children in (source_fields, installed_fields):
            tags = [node.attrib["type"] for node in children]
            start = tags.index(fields_in_order[0])
            assert tuple(tags[start:start + len(fields_in_order)]) == fields_in_order
        for name in fields_in_order[1:-1]:
            node, = [item for item in installed_fields if item.attrib.get("type") == name]
            assert node.attrib.get("minOccurs") == "0", name
    stock = civ_schema.with_name("CIV4LeaderHeadInfos.xml")
    leader_root = ET.parse(stock).getroot()
    assert leader_root.tag == "{x-schema:CIV4CivilizationsSchema.xml}Civ4LeaderHeadInfos"
    leaders = leader_root.findall(".//{*}LeaderHeadInfo")
    assert leaders and all(leader.find("{*}" + tag) is None
                           for leader in leaders for tag in expected_fields)
    text_xml = assets / "Text/CIV4GameText_GenderDiplomacy.xml"
    text = {row.findtext("{*}Tag"): row for row in ET.parse(text_xml).getroot().findall("{*}TEXT")}
    for row in records:
        description = row.findtext("{*}Description")
        assert all(text[description].findtext("{*}" + language) for language in (
            "English", "French", "German", "Italian", "Spanish",
        )), description
    print(f"Verified installed loader path, both authored genders and {len(expected_fields)} optional leader fields")
# XANA: 12-08-2026 Check installed Gender loader assets (ChatGPT)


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
    # XANA: 12-08-2026 Check installed Gender loader assets (ChatGPT)
    parser.add_argument("--verify-assets", action="store_true")
    args = parser.parse_args()
    if args.verify_assets:
        check_installed_assets()
    # XANA: 12-08-2026 Check installed Gender loader assets (ChatGPT)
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
