"""Check the real optional event expiry scalar reader with a mock XML cursor."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--source", type=Path, default=ROOT / "CvGameCoreDLL/CvInfo_RandomEvent.cpp")
p.add_argument("--expect-original", action="store_true")
p.add_argument("--verify-assets", action="store_true")
a = p.parse_args()
source = a.source.read_text()
header = (ROOT / "CvGameCoreDLL/CvXMLLoadUtility.h").read_text()
loader = (ROOT / "CvGameCoreDLL/CvXMLLoadUtilityGet.cpp").read_text()

tag = "iUnitPromotionExpireTurns"
call = re.search(r'^\s*(pXML->GetChildXmlValByName\(&m_iExpireTurns, "' + tag +
                 r'"(?:, [^)]*)?\);)$', source, re.M).group(1)
init = re.search(r"m_iExpireTurns\([^)]*\)", source).group()
decl = re.search(r"bool GetChildXmlValByName\(int\* r, TCHAR const\* szName,[\s\S]*?;", header).group()

def definition(anchor):
    start = loader.index(anchor)
    return loader[start:loader.index("\n}", start) + 2]

assign = definition("template<class T>\nvoid assignDefault(")
safe = definition("template<class T> // advc: template\nbool SafeGetLastNodeValue(")
read = definition("bool CvXMLLoadUtility::GetChildXmlValByName(int*")

if a.verify_assets:
    path = ROOT / "Assets/XML/Events"
    schema = ET.parse(path / "CIV4EventSchema.xml")
    assert len([e for e in schema.iter() if e.get("type") == tag and
                e.get("minOccurs") == "0"]) == 1
    events = ET.parse(path / "CIV4EventInfos.xml")
    values = [int(e.text) for e in events.iter() if e.tag.rsplit("}", 1)[-1] == tag]
    assert values == [7]


STUB = r"""
#include <cassert>
#include <climits>
#include <cstdio>
#include <string>

typedef char TCHAR;
const int MIN_INT = INT_MIN;
std::string const szAssertMsg("Missing XML child ");
int diagnostics = 0;
int missing = 0;
void recordError(const char* message)
{
    ++diagnostics;
    if (std::string(message).find(szAssertMsg) == 0)
        ++missing;
}
#define FErrorMsg(message) recordError(message)
#define FAssertMsg(condition, message) do { if (!(condition)) recordError(message); } while (false)
struct FXml
{
    enum Form { OMITTED, VALUE, EMPTY, WRONG_TYPE };
    FXml() : form(OMITTED), value(0), depth(0) {}
    Form form;
    int value;
    int depth;
    std::string tag;
};
struct XmlInterface
{
    bool SetToChildByTagName(FXml* xml, const char* tag)
    {
        assert(xml->depth == 0);
        if (xml->form == FXml::OMITTED || xml->tag != tag) return false;
        ++xml->depth;
        return true;
    }
    void SetToParent(FXml* xml)
    {
        assert(xml->depth == 1);
        --xml->depth;
    }
    int GetLastNodeTextSize(FXml* xml)
    {
        assert(xml->depth == 1);
        return xml->form == FXml::EMPTY ? 0 : 1;
    }
    bool GetLastNodeValue(FXml* xml, int* result)
    {
        assert(xml->depth == 1);
        if (xml->form != FXml::VALUE) return false;
        *result = xml->value;
        return true;
    }
};
struct DLL
{
    XmlInterface instance;
    XmlInterface* getXMLIFace() { return &instance; }
} dll;
DLL* const gDLL = &dll;
class CvXMLLoadUtility
{
    struct Data { bool bAssertMandatory; } state;
    Data* m;
    FXml* m_pFXml;
public:
    CvXMLLoadUtility(FXml& xml, bool mandatory) : m(&state), m_pFXml(&xml)
    {
        m->bAssertMandatory = mandatory;
    }
    INT_DECL
    bool SkipToNextVal() { return true; }
};
"""

CASE = r"""
class CvEventInfo {
    int m_iExpireTurns;
public:
    CvEventInfo() : INITIALIZER {}
    void readSelected(CvXMLLoadUtility* pXML) { CALL }
    int getPromotionExpireTurns() const { return m_iExpireTurns; }
};

int main()
{
    int const values[] = {0, -1, -12, 1, 7, INT_MAX, INT_MIN};
    int cases = 0;
    int omissionFailures = 0;
    for (int mandatory = 0; mandatory < 2; ++mandatory)
    for (int f = FXml::OMITTED; f <= FXml::WRONG_TYPE; ++f)
    for (unsigned int v = 0; v < sizeof(values) / sizeof(*values); ++v)
    {
        CvEventInfo info;
        FXml xml;
        assert(info.getPromotionExpireTurns() == 0);
        xml.tag = "iUnitPromotionExpireTurns";
        xml.form = FXml::VALUE;
        xml.value = 42;
        CvXMLLoadUtility reader(xml, mandatory != 0);
        info.readSelected(&reader);
        assert(info.getPromotionExpireTurns() == 42);
        assert(xml.depth == 0);
        xml.form = static_cast<FXml::Form>(f);
        xml.value = values[v];
        int const prior = diagnostics;
        int const missingBefore = missing;
        info.readSelected(&reader);
        int const defaultValue = EXPECT_ORIGINAL && !mandatory ? MIN_INT : 0;
        if (xml.form == FXml::OMITTED)
        {
            assert(info.getPromotionExpireTurns() == defaultValue);
            if (info.getPromotionExpireTurns() != 0 || missing != missingBefore)
                ++omissionFailures;
            assert(diagnostics - prior == (EXPECT_ORIGINAL && mandatory ? 1 : 0));
        }
        else if (xml.form == FXml::VALUE)
        {
            assert(info.getPromotionExpireTurns() == xml.value);
            assert(diagnostics == prior);
        }
        else
        {
            assert(info.getPromotionExpireTurns() == (EXPECT_ORIGINAL ? MIN_INT : 0));
            assert(diagnostics - prior == 1);
        }
        assert(xml.depth == 0);
        ++cases;
    }
    assert(omissionFailures == (EXPECT_ORIGINAL ? 14 : 0));
    std::printf("%d event XML cases, %d omission mismatches\n", cases, omissionFailures);
}
"""

cpp = (STUB.replace("INT_DECL", decl) + assign + "\n" + safe + "\n" + read + "\n" +
       CASE.replace("INITIALIZER", init).replace("CALL", call)
           .replace("EXPECT_ORIGINAL", "true" if a.expect_original else "false"))
with tempfile.TemporaryDirectory() as tmp:
    directory = Path(tmp)
    src = directory / "check.cpp"
    out = directory / "check"
    src.write_text(cpp)
    opts = ["-std=c++03", "-fno-exceptions", "-Wall", "-Wextra", "-Werror", "-pedantic-errors",
            "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
    subprocess.run([os.environ.get("CXX", "g++"), *opts, str(src), "-o", str(out)], check=True)
    subprocess.run([str(out)], env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"}, check=True)
