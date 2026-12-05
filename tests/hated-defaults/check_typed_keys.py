#!/usr/bin/env python3
"""Compile the actual hated XML calls and readers with a small C++03 XML stub."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2] / "CvGameCoreDLL"


def extract(contents, signature):
    start = contents.index(signature)
    return contents[start:contents.index("\n}", start) + 2]


SUPPORT = r'''
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <string>

typedef char TCHAR;
class CvString : public std::string {
public:
    bool IsEmpty() const { return empty(); }
    operator const char*() const { return c_str(); }
};

enum CivicTypes { NO_CIVIC = -1, CIVIC_ZERO, CIVIC_ONE };
enum ReligionTypes { NO_RELIGION = -1, RELIGION_ZERO, RELIGION_ONE };
struct Info {
    const char* type;
    const char* getType() const { return type; }
};
struct Globals {
    Info civics[2], religions[2];
    int getNumCivicInfos() const { return 2; }
    int getNumReligionInfos() const { return 2; }
    const Info& getInfo(CivicTypes e) const { return civics[e]; }
    const Info& getInfo(ReligionTypes e) const { return religions[e]; }
} GC = {{{"CIVIC_DESPOTISM"}, {"CIVIC_HEREDITARY_RULE"}},
        {{"RELIGION_TEST_ZERO"}, {"RELIGION_TEST_ONE"}}};

int asserts, unknown;
std::string const szAssertMsg("Missing XML child ");
#define FAssertMsg(condition, message) do { if (!(condition)) ++asserts; } while (false)
#define FErrorMsg(message) (++asserts)
#define FAssertInfoEnum(value) FAssertMsg(static_cast<int>(value) >= -1 && \
        static_cast<int>(value) < 2, "Out of bounds")

struct FXml {
    std::map<std::string, std::string> tags;
    const std::string* value;
};
struct XmlInterface {
    bool SetToChildByTagName(FXml* xml, const char* name) const {
        if (xml->value) std::abort();
        std::map<std::string, std::string>::const_iterator it = xml->tags.find(name);
        if (it == xml->tags.end()) return false;
        xml->value = &it->second;
        return true;
    }
    bool GetLastNodeValue(FXml* xml, std::string& result) const {
        if (!xml->value) return false;
        result = *xml->value;
        return true;
    }
    void SetToParent(FXml* xml) const { xml->value = NULL; }
};
struct Dll {
    XmlInterface iface;
    XmlInterface* getXMLIFace() { return &iface; }
} dll, *gDLL = &dll;

class CvXMLLoadUtility {
    struct Options { bool bAssertMandatory; } options;
    Options* m;
    FXml* m_pFXml;
    bool SkipToNextVal() { return true; }
    template<typename T, bool bENUM = true> struct InfoIDFromChild;
public:
    CvXMLLoadUtility(FXml& xml) : m(&options), m_pFXml(&xml) {
        options.bAssertMandatory = true;
    }
    bool GetChildXmlValByName(std::string&, const char*, const char* = NULL);
    void SetGlobalTypeFromChildXmlVal(int&, const char*, bool = false);
    static int FindInInfoClass(const char* key) {
        const std::string name(key);
        if (name == "CIVIC_DESPOTISM" || name == "RELIGION_TEST_ZERO") return 0;
        if (name == "CIVIC_HEREDITARY_RULE" || name == "RELIGION_TEST_ONE" ||
            name == "TECH_MEDITATION") return 1;
        if (name == "TECH_EXTREME_KEY") return INT_MAX;
        if (name != "NONE") ++unknown;
        return -1;
    }
    static int getGlobalEnumFromString(const char* key) { return FindInInfoClass(key); }
    template<typename T> void SetInfoIDFromChildXmlVal(T& value, const char* tag) {
        InfoIDFromChild<T>::set(*this, value, tag);
    }
};
'''


CHECKS = r'''
int check(const char* civic, const char* religion, CivicTypes oldC, ReligionTypes oldR,
        CivicTypes newC, ReligionTypes newR, int expectAsserts, int expectUnknown) {
    FXml xml;
    xml.value = NULL;
    if (civic) xml.tags["HateCivic"] = civic;
    if (religion) xml.tags["HateReligion"] = religion;
    CvXMLLoadUtility reader(xml);
    asserts = unknown = 0;
    readFields(&reader, oldC, oldR);
    if (oldC == newC && oldR == newR && asserts == expectAsserts &&
            unknown == expectUnknown && !xml.value)
        return 0;
    std::fprintf(stderr, "HateCivic=%s HateReligion=%s got civic=%d religion=%d assertions=%d unknown=%d\n",
            civic ? civic : "<absent>", religion ? religion : "<absent>", int(oldC), int(oldR), asserts, unknown);
    return 1;
}

int main(int argc, char** argv) {
    std::string const mode = argc > 1 ? argv[1] : "all";
    int failures = 0;
    if (mode == "all" || mode == "valid") {
        failures += check(NULL, NULL, NO_CIVIC, NO_RELIGION, NO_CIVIC, NO_RELIGION, 0, 0);
        failures += check("", "", CIVIC_ZERO, RELIGION_ZERO, CIVIC_ZERO, RELIGION_ZERO, 0, 0);
        failures += check("NONE", "NONE", CIVIC_ZERO, RELIGION_ONE, NO_CIVIC, NO_RELIGION, 0, 0);
        failures += check("CIVIC_HEREDITARY_RULE", "RELIGION_TEST_ZERO", CIVIC_ZERO, RELIGION_ONE,
                          CIVIC_ONE, RELIGION_ZERO, 0, 0);
    }
    if (mode == "all" || mode == "inherit") {
        failures += check(NULL, NULL, CIVIC_ZERO, RELIGION_ZERO, CIVIC_ZERO, RELIGION_ZERO, 0, 0);
        failures += check("CIVIC_DESPOTISM", NULL, CIVIC_ONE, RELIGION_ONE, CIVIC_ZERO, RELIGION_ONE, 0, 0);
    }
    if (mode == "all" || mode == "wrong") {
        failures += check("TECH_MEDITATION", "CIVIC_HEREDITARY_RULE", CIVIC_ZERO, RELIGION_ZERO,
                          NO_CIVIC, NO_RELIGION, 2, 0);
        failures += check("RELIGION_TEST_ZERO", "TECH_MEDITATION", CIVIC_ONE, RELIGION_ZERO,
                          NO_CIVIC, NO_RELIGION, 2, 0);
    }
    if (mode == "all" || mode == "bad") {
        failures += check("TECH_EXTREME_KEY", "TECH_EXTREME_KEY", CIVIC_ZERO, RELIGION_ZERO,
                          NO_CIVIC, NO_RELIGION, 2, 0);
        failures += check("UNREGISTERED", "UNREGISTERED", CIVIC_ONE, RELIGION_ONE,
                          NO_CIVIC, NO_RELIGION, 0, 2);
    }
    if (failures) return 1;
    std::printf("typed hated key checks passed: %s\n", mode.c_str());
    return 0;
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "CvInfo_Civilization.cpp")
    parser.add_argument("--mode", default="all", choices=("all", "valid", "inherit", "wrong", "bad"))
    args = parser.parse_args()
    source = args.source.read_text(encoding="utf-8")
    header = (ROOT / "CvXMLLoadUtility.h").read_text(encoding="utf-8")
    loader = (ROOT / "CvXMLLoadUtilityGet.cpp").read_text(encoding="utf-8")
    xml_code = "\n".join(extract(loader, signature) for signature in (
        "void assignDefault(std::string&",
        "bool SafeGetLastNodeValue(FXml* pXml, std::string&",
        "bool CvXMLLoadUtility::GetChildXmlValByName(std::string&",
        "void CvXMLLoadUtility::SetGlobalTypeFromChildXmlVal(",
    ))
    typed = header.split("\ttemplate<typename T>\n\tstruct InfoIDFromChild<T, true>", 1)[1].split("\n\t};", 1)[0]
    typed = "template<typename T>\nstruct CvXMLLoadUtility::InfoIDFromChild<T, true>" + typed + "\n};\n"
    helper = ""
    if "// ChatGPT: Validate these optional feature keys" in source:
        helper = extract(source, "// ChatGPT: Validate these optional feature keys")
    original_marker = "// XANA: 05-24-2025 Hate Civic and Religion Diplomacy"
    tail = source[source.index('"FavoriteReligion");', source.index("bool CvLeaderHeadInfo::read(")):]
    read_fields = tail.split(original_marker, 2)[1]
    assert "m_eHateCivic" in read_fields and "m_eHateReligion" in read_fields
    with tempfile.TemporaryDirectory() as d:
        cpp = Path(d) / "fixture.cpp"
        binary = Path(d) / "fixture"
        cpp.write_text("\n".join((SUPPORT, xml_code, typed, helper,
            "void readFields(CvXMLLoadUtility* pXML, CivicTypes& m_eHateCivic, "
            "ReligionTypes& m_eHateReligion) {" + read_fields + "}", CHECKS)), encoding="utf-8")
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++03", "-pedantic-errors", "-fno-exceptions",
                        "-Wall", "-Wextra", "-fsanitize=undefined", "-fno-sanitize-recover=undefined",
                        str(cpp), "-o", str(binary)], check=True)
        return subprocess.run([str(binary), args.mode], check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
