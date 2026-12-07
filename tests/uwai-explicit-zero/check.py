#!/usr/bin/env python3
"""Compile selected production bodies against offline Civ4 interface doubles."""
import argparse
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DLL = ROOT / "CvGameCoreDLL"
ASPECT_XML = ROOT / "Assets/XML/GameInfo/CIV4WarUtilityAspectAIInfos.xml"
SCHEMA = ROOT / "Assets/XML/Civilizations/CIV4CivilizationsSchema.xml"
LEGACY = "WarAspectWeightModifiers"
EXPLICIT = "WarAspectWeightOverrides"


def body(source, start):
    """Extract a definition with balanced braces, skipping comments/strings."""
    index = source.index(start)
    opened = 0
    for token in re.finditer(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|[{}]',
                             source[index:], re.S):
        if token[0] == "{":
            opened += 1
        elif token[0] == "}":
            opened -= 1
            if not opened:
                return source[index:index + token.end()]
    raise AssertionError("unbalanced definition: " + start)


def schema_and_keys():
    document = ET.parse(ASPECT_XML).getroot()
    namespace = document.tag.split("}")[0] + "}"
    keys = {}
    for row in document.iter(namespace + "WarUtilityAspectAIInfo"):
        key = row.findtext(namespace + "Type")
        assert key not in keys
        keys[key] = int(row.findtext(namespace + "iAIWeight"))
    assert len(keys) == 29
    xdr = "{urn:schemas-microsoft-com:xml-data}"
    dt = "{urn:schemas-microsoft-com:datatypes}"
    declarations = {e.attrib["name"]: e for e in ET.parse(SCHEMA).iter(xdr + "ElementType")}

    def child_types(name):
        return [e.attrib["type"] for e in declarations[name].findall(xdr + "element")]

    assert child_types("WarAspectWeightModifier") == ["WarAspectType", "iWeightModifier"]
    assert declarations["iWeightModifier"].attrib[dt + "type"] == "int"
    for tag in (LEGACY, EXPLICIT):
        assert child_types(tag) == ["WarAspectWeightModifier"]
        row = declarations[tag].find(xdr + "element")
        assert row.attrib["minOccurs"] == "0" and row.attrib["maxOccurs"] == "*"
        decl = [e for e in declarations["LeaderHeadInfo"].findall(xdr + "element")
                if e.attrib["type"] == tag]
        assert len(decl) == 1 and decl[0].attrib["minOccurs"] == "0"
    leaders = child_types("LeaderHeadInfo")
    assert leaders[leaders.index(LEGACY) + 1] == EXPLICIT
    return keys


def make_nodes(keys):
    result = ["static void loadAspectTable() {"]
    for key, percent in keys.items():
        result.append(f"    GC.add({json.dumps(key)}, {percent});")
    result.append("}")
    for fixture, function in (("regression.xml", "makeRegression"),
                              ("example-leaders.xml", "makeExamples")):
        parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
        tree = ET.parse(HERE / fixture, parser).getroot()
        result.append(f"static void {function}(Node& root) {{")
        counter = 0

        def add_node(elem, parent):
            nonlocal counter
            counter += 1
            name = f"n{counter}"
            tag = "#" if elem.tag is ET.Comment else elem.tag
            expr = f'{parent}.add({json.dumps(tag)}, {json.dumps((elem.text or "").strip())})'
            if len(elem):
                result.append(f"    Node& {name} = {expr};")
                for child in elem:
                    add_node(child, name)
            else:
                result.append(f"    {expr};")

        for child in tree:
            add_node(child, "root")
        result.append("}")
    return "\n".join(result)


def production():
    info = (DLL / "CvInfo_Civilization.cpp").read_text()
    header = (DLL / "CvInfo_Civilization.h").read_text()
    evaluator = (DLL / "WarUtilityAspect.cpp").read_text()
    uwai = (DLL / "UWAI.h").read_text()
    ctor = body(info, "CvLeaderHeadInfo::CvLeaderHeadInfo()")
    assert "m_prWarUtilityAspects(NULL)" in ctor
    copy = body(info, "CvLeaderHeadInfo::CvLeaderHeadInfo(CvLeaderHeadInfo")
    destroy = body(info, "CvLeaderHeadInfo::~CvLeaderHeadInfo()")
    read = body(info, "bool CvLeaderHeadInfo::read(CvXMLLoadUtility* pXML)")
    wired = re.findall(r'^\s*(readWarUtilityAspectWeights\(\*pXML,.*\);)$', read, re.M)
    assert len(wired) == 2
    stream_read = body(info, "void CvLeaderHeadInfo::read(FDataStreamBase* stream)")
    stream_write = body(info, "void CvLeaderHeadInfo::write(FDataStreamBase* stream)")
    assert "readWarUtilityAspectWeights(*stream);" in stream_read
    assert "writeWarUtilityAspectWeights(*stream);" in stream_write
    assert "#define ENABLE_XML_FILE_CACHE 0" in (DLL / "CvInfo_Base.h").read_text()
    loader = (DLL / "CvXMLLoadUtilitySet.cpp").read_text()
    assert loader.index("LoadGlobalClassInfo(GC.m_paWarUtilityAspectAIInfo,") < loader.index(
        "LoadGlobalClassInfo(GC.m_paLeaderHeadInfo,")
    leader_call = re.search(r"LoadGlobalClassInfo\(GC\.m_paLeaderHeadInfo,[^;]+;", loader)[0]
    assert leader_call.endswith('LeaderHeadInfo", false);')
    assert "new T(*pDefaultClassInfo)" in loader
    team = (DLL / "WarEvaluator.cpp").read_text()
    assert re.search(r"fillWithAspects\(apAspects\);\s*for \(MemberIter[^\n]+\n"
                     r"\s*evaluate\(itMember->getID\(\), apAspects\);", team)
    assert "apAspects[i]->utility()" in team

    definitions = [
        body(info, "template<typename T>\n\tvoid allocCopy"),
        body(info, "int warUtilityAspectId("),
        body(info, "bool CvLeaderHeadInfo::getWarUtilityAspectWeight("),
        body(info, "void CvLeaderHeadInfo::setWarUtilityAspectWeight("),
        body(info, "void CvLeaderHeadInfo::readWarUtilityAspectWeights(CvXMLLoadUtility&"),
        body(info, "void CvLeaderHeadInfo::readWarUtilityAspectWeights(FDataStreamBase&"),
        body(info, "void CvLeaderHeadInfo::writeWarUtilityAspectWeights("),
        body(evaluator, "void WarUtilityAspect::reset()"),
        body(evaluator, "int WarUtilityAspect::evaluate(MilitaryAnalyst const&"),
        "scaled TestUWAI::" + body(uwai, "scaled aspectWeight(")[len("scaled "):],
    ]
    storage = body(header, "struct WarUtilityAspectWeight") + ";"
    stubs = [
        "CvLeaderHeadInfo::CvLeaderHeadInfo(CvLeaderHeadInfo const& kOther) : "
        "m_prWarUtilityAspects(NULL) { "
        + re.search(r"allocCopy\(m_prWarUtilityAspects,[^;]+;", copy)[0] + " }",
        "CvLeaderHeadInfo::~CvLeaderHeadInfo() { "
        + re.search(r"SAFE_DELETE_ARRAY\(m_prWarUtilityAspects\);", destroy)[0] + " }",
        "void CvLeaderHeadInfo::read(CvXMLLoadUtility* pXML) { " + "\n".join(wired) + " }",
    ]
    return storage, "\n\n".join(definitions + stubs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sanitize", action="store_true", help="run with ASan and UBSan")
    parser.add_argument("--negative-controls", action="store_true")
    args = parser.parse_args()
    keys = schema_and_keys()
    storage, definitions = production()
    compiler = shlex.split(os.environ.get("CXX", "c++"))
    flags = ["-std=c++03", "-Wall", "-Wextra", "-Werror", "-pedantic"]
    if args.sanitize:
        flags += ["-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                  "-fno-pie", "-no-pie"]
    controls = [
        ("would reinterpret legacy zero", "bExplicit || iPercent != 0",
         "bExplicit || iPercent >= 0"),
        ("would erase teammate utility", "\t\treset();\n\t\treturn utility();",
         "\t\tm_iU = 0;\n\t\treset();\n\t\treturn utility();"),
        ("would accept wrong-domain IDs", "std::strcmp(szType, szAspectType) == 0", "true"),
    ]
    with tempfile.TemporaryDirectory(prefix="uwai-explicit-zero-") as folder:
        directory = Path(folder)
        (directory / "storage.inc").write_text(storage)
        (directory / "fixture.inc").write_text(make_nodes(keys))
        binary = directory / "check"

        def run(source, expected_failure=None):
            (directory / "production.inc").write_text(source)
            subprocess.run(compiler + flags + ["-I", str(directory), str(HERE / "check.cpp"),
                                               "-o", str(binary)], check=True)
            completed = subprocess.run([str(binary)], cwd=directory,
                                       capture_output=True, text=True)
            if expected_failure:
                assert completed.returncode != 0 and "FAIL:" in completed.stderr, completed
                print(f"PASS negative control ({expected_failure}): {completed.stderr.strip()}")
            else:
                print(completed.stdout, end="")
                if completed.returncode:
                    raise SystemExit(completed.stderr or completed.returncode)

        run(definitions)
        if args.negative_controls:
            for label, old, new in controls:
                assert definitions.count(old) == 1, label
                run(definitions.replace(old, new), label)


if __name__ == "__main__":
    main()
