#!/usr/bin/env python3
"""Host C++03 regression for the optional signed promotion HP XML field."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET


def extract(pattern, source):
    match = re.search(pattern, source, flags=re.S | re.M)
    if not match:
        raise ValueError("Cannot extract production source: " + pattern)
    return match.group(0)


def load(path):
    return re.sub(r"/\*.*?\*/|//[^\n]*", "", path.read_text(encoding="latin-1"), flags=re.S)


def fixture(root, original):
    dll = root / "CvGameCoreDLL"
    units = root / "Assets/XML/Units"
    tag = "iMaxHPValueChange"
    infos = ET.parse(units / "CIV4PromotionInfos.xml")
    records = list(infos.iterfind(".//{*}PromotionInfo"))
    if not records or any(record.find("{*}" + tag) is not None for record in records):
        raise ValueError("Expected installed promotion records with omitted " + tag)

    parser = load(dll / "CvXMLLoadUtilityGet.cpp")
    header = load(dll / "CvXMLLoadUtility.h")
    traits = load(dll / "IntegerTraits.h")
    asserts = load(dll / "FAssert.h")
    info = load(dll / "CvInfo_Unit.cpp")
    loader = load(dll / "CvXMLLoadUtility.cpp")
    replacements = {
        "LIMITS": "\n".join(extract(r"^#define[ \t]+" + name + r"[ \t]+[^\n]+", traits)
                            for name in ("MAX_INT", "MIN_INT")),
        "ASSIGN": extract(r"template<class T>\s+void assignDefault\(T&[^}]+\}", parser),
        "SAFE_GET": extract(r"template<class T>\s+bool SafeGetLastNodeValue\(FXml\* pXml, T&.*?^\}", parser),
        "DECL": extract(r"bool GetChildXmlValByName\(int\* r, TCHAR const\* szName,[^;]+;", header),
        "OVERLOAD": extract(r"bool CvXMLLoadUtility::GetChildXmlValByName\(int\*.*?^\}", parser),
        "SET_MANDATORY": extract(r"void CvXMLLoadUtility::setAssertMandatoryEnabled\(bool b\).*?^\}", parser),
        "INIT_MANDATORY": extract(r"m->bAssertMandatory = (?:true|false);", loader),
        "RELEASE_ASSERT": extract(r"^#define FAssertMsg\(expr, msg\) \(void\)0", asserts),
        "ERROR": extract(r"^#define FErrorMsg\(msg\) FAssertMsg\(false, msg\)", asserts),
        "PROMOTION_READ": extract(r"pXML->GetChildXmlValByName\(&m_iMaxHPValueChange, [^;]+;", info),
        "RECORDS": str(len(records)),
        "IS_ORIGINAL": "true" if original else "false",
    }
    return re.sub(r"@([A-Z_]+)@", lambda m: replacements[m.group(1)], SOURCE)


SOURCE = r'''
#include <cassert>
#include <cstring>
#include <iostream>
#include <string>

@LIMITS@
typedef char TCHAR;
static int diagnostics = 0;
#ifdef _DEBUG
// Capture the diagnostic that Win32 FAssertMsg would show without opening a dialog.
#define FAssertMsg(expr, msg) do { if (!(expr)) { (void)(msg); ++diagnostics; } } while (false)
static bool const debug = true;
#else
@RELEASE_ASSERT@
static bool const debug = false;
#endif
@ERROR@

struct FXml { bool present, child; int value, textSize; };
struct XmlIFace {
    bool SetToChildByTagName(FXml* xml, TCHAR const* name) const {
        assert(!xml->child && std::strcmp(name, "iMaxHPValueChange") == 0);
        return xml->child = xml->present;
    }
    void SetToParent(FXml* xml) const { assert(xml->child); xml->child = false; }
    int GetLastNodeTextSize(FXml* xml) const { assert(xml->child); return xml->textSize; }
    bool GetLastNodeValue(FXml* xml, int* out) const {
        assert(xml->child);
        *out = xml->value;
        return true;
    }
};
struct DLL {
    XmlIFace iface;
    XmlIFace* getXMLIFace() { return &iface; }
} dll;
DLL* gDLL = &dll;

@ASSIGN@
@SAFE_GET@
class CvXMLLoadUtility {
    struct Data { bool bAssertMandatory; } data;
    Data* m;
    FXml* m_pFXml;
    std::string szAssertMsg;
    bool SkipToNextVal() const { return true; }
public:
    explicit CvXMLLoadUtility(FXml& xml) : m(&data), m_pFXml(&xml), szAssertMsg("Unable to find node ") {
        @INIT_MANDATORY@
    }
    @DECL@
    void setAssertMandatoryEnabled(bool b);
};
@SET_MANDATORY@
@OVERLOAD@

int readPromotionField(CvXMLLoadUtility* pXML) {
    int m_iMaxHPValueChange = 73; // Verify the reader actually overwrites an old value.
    @PROMOTION_READ@
    return m_iMaxHPValueChange;
}

int main() {
    bool const original = @IS_ORIGINAL@;
    FXml xml = {false, false, 0, 0};
    CvXMLLoadUtility loader(xml);
    for (int mode = 0; mode != 2; ++mode) {
        bool const mandatory = mode == 0;
        if (!mandatory)
            loader.setAssertMandatoryEnabled(false); // Optional loader behavior, not a shipped caller.
        diagnostics = 0;
        for (int i = 0; i != @RECORDS@; ++i) {
            assert(readPromotionField(&loader) == (original && !mandatory ? MIN_INT : 0));
            assert(!xml.child);
        }
        assert(diagnostics == (original && mandatory && debug ? @RECORDS@ : 0));
        xml.present = true;
        int const values[] = {MIN_INT, -100, -7, 0, 9, MAX_INT};
        for (unsigned int i = 0; i != sizeof(values) / sizeof(*values); ++i) {
            xml.value = values[i];
            xml.textSize = 1;
            diagnostics = 0;
            assert(readPromotionField(&loader) == values[i]);
            assert(!xml.child && diagnostics == 0);
        }
        xml.textSize = 0;
        diagnostics = 0;
        assert(readPromotionField(&loader) == (original ? MIN_INT : 0));
        assert(!xml.child && diagnostics == (debug ? 1 : 0));
        xml.present = false;
    }
    std::cout << (original ? "Original control" : "Fixed reader")
        << (debug ? " debug" : " release") << ": " << @RECORDS@
        << " stock omissions, signed explicit values, empty value, cursor restoration passed\n";
}
'''


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[2])
    cli.add_argument("--expect-original", action="store_true")
    cli.add_argument("--cxx", default=os.getenv("CXX", "g++"))
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        cpp = Path(tmp) / "check.cpp"
        cpp.write_text(fixture(args.source_root, args.expect_original), encoding="utf-8")
        for defines in (["-D_DEBUG"], []):
            binary = Path(tmp) / "check"
            subprocess.run([args.cxx, "-std=c++03", "-pedantic-errors", "-Wall", "-Wextra",
                            "-Werror", "-fno-exceptions", *defines, str(cpp), "-o", str(binary)], check=True)
            subprocess.run([str(binary)], check=True)
