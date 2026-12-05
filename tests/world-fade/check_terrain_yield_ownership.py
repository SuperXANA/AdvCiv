#!/usr/bin/env python3
"""Exercise the real terrain yield entry and list reader in a C++03 fixture."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


PRELUDE = r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#define FAssertMsg(expr, msg) assert(expr)
static std::size_t deletedArrays = 0;
void deleteArray(int*& p)
{
    if (p != NULL)
    {
        ++deletedArrays;
        delete[] p;
        p = NULL;
    }
}
#define SAFE_DELETE_ARRAY(p) deleteArray(p)

enum YieldTypes { YIELD_FOOD, YIELD_PRODUCTION, YIELD_COMMERCE, NUM_YIELD_TYPES };
enum TerrainTypes { TERRAIN_GRASS, TERRAIN_PLAINS };
enum LocationTypes { INLAND_ONLY, RIVERSIDE_ONLY };

struct Xml {
    enum Node { ENTRY, LIST, VALUE };
    Node node;
    bool hasList;
    int count;
    int index;
    int values[NUM_YIELD_TYPES];
    Xml(int n = -1, int food = 0, int production = 0, int commerce = 0)
        : node(ENTRY), hasList(n >= 0), count(n), index(0)
    {
        assert(n <= NUM_YIELD_TYPES);
        values[0] = food;
        values[1] = production;
        values[2] = commerce;
    }
    bool SetToChildByTagName(Xml* p, char const* name)
    {
        assert(p == this && node == ENTRY && std::strcmp(name, "TerrainYields") == 0);
        if (!hasList)
            return false;
        node = LIST;
        return true;
    }
    void SetToParent(Xml* p)
    {
        assert(p == this && node != ENTRY);
        node = (node == VALUE ? LIST : ENTRY);
    }
    int GetNumChildren(Xml* p) const
    {
        assert(p == this && node == LIST);
        return count;
    }
};

struct Dll {
    Xml* xml;
    Xml* getXMLIFace() const { return xml; }
} dll, *gDLL = &dll;

struct CvString {
    char const* GetCString() const { return "test.xml"; }
};
struct Globals {
    CvString getCurrentXMLFile() const { return CvString(); }
} GC;

struct CvXMLLoadUtility {
    Xml* m_pFXml;
    Xml* GetXML() const { return m_pFXml; }
    explicit CvXMLLoadUtility(Xml& xml) : m_pFXml(&xml) { dll.xml = &xml; }
    bool SkipToNextVal() const { return true; }
    bool GetChildXmlVal(int& value)
    {
        assert(m_pFXml->node == Xml::LIST && m_pFXml->count > 0);
        m_pFXml->node = Xml::VALUE;
        m_pFXml->index = 0;
        value = m_pFXml->values[0];
        return true;
    }
    bool GetNextXmlVal(int& value)
    {
        assert(m_pFXml->node == Xml::VALUE);
        assert(++m_pFXml->index < m_pFXml->count);
        value = m_pFXml->values[m_pFXml->index];
        return true;
    }
    void errorMessage(char const*) const { std::abort(); }
    template<class T> void InitList(T** ppList, int iListLen, T val = 0);
    int SetYieldArray(int** ppiYield);
    int SetYields(int** ppiYield);
};
'''

DRIVER = r'''
void read(TerrainYieldChangeData& entry, Xml xml = Xml())
{
    CvXMLLoadUtility xmlReader(xml);
    assert(entry.read(&xmlReader));
    assert(xml.node == Xml::ENTRY);
}
void checkYields(TerrainYieldChangeData const& entry, int food, int production, int commerce)
{
    assert(entry.getYieldChange(YIELD_FOOD) == food);
    assert(entry.getYieldChange(YIELD_PRODUCTION) == production);
    assert(entry.getYieldChange(YIELD_COMMERCE) == commerce);
}
int main()
{
    {
        TerrainYieldChangeData source(TERRAIN_GRASS, INLAND_ONLY);
        TerrainYieldChangeData absent(TERRAIN_PLAINS, RIVERSIDE_ONLY);
        assert(source.getYieldChangesArray() == NULL);
        checkYields(source, 0, 0, 0);
        TerrainYieldChangeData emptyCopy(absent);
        assert(emptyCopy.getYieldChangesArray() == NULL);
        assert(emptyCopy.getTerrainType() == TERRAIN_PLAINS);
        assert(emptyCopy.getTerrainLocationType() == RIVERSIDE_ONLY);

        read(source, Xml(3, 5, -2, 9));
        assert(source.getYieldChangesArray() != NULL);
        checkYields(source, 5, -2, 9);
        TerrainYieldChangeData copy(source);
        assert(copy.getYieldChangesArray() != source.getYieldChangesArray());
        checkYields(copy, 5, -2, 9);

        // InitList keeps existing entries for omitted/partial rereads.
        read(source, Xml(1, 7));
        read(source);
        read(source, Xml(0));
        checkYields(source, 7, -2, 9);
        checkYields(copy, 5, -2, 9);
        assert(deletedArrays == 0);

        // Assignment clones values and location, even with an occupied target.
        absent = copy;
        assert(absent.getYieldChangesArray() != copy.getYieldChangesArray());
        assert(absent.getTerrainType() == TERRAIN_GRASS);
        assert(absent.getTerrainLocationType() == INLAND_ONLY);
        absent = source;
        assert(absent.getYieldChangesArray() != source.getYieldChangesArray());
        TerrainYieldChangeData const& self = absent;
        absent = self;
        checkYields(absent, 7, -2, 9);
        assert(deletedArrays == 0);
        absent = emptyCopy;
        assert(absent.getYieldChangesArray() == NULL && deletedArrays == 1);
        assert(absent.getTerrainType() == TERRAIN_PLAINS);
        assert(absent.getTerrainLocationType() == RIVERSIDE_ONLY);
        checkYields(absent, 0, 0, 0);

        read(absent); // Omitted list on a fresh record still creates zero defaults.
        checkYields(absent, 0, 0, 0);
        assert(absent.getYieldChangesArray() != NULL && deletedArrays == 1);
    }
    assert(deletedArrays == 4);
    {
        std::vector<TerrainYieldChangeData> entries;
        entries.reserve(1);
        std::size_t const initialCapacity = entries.capacity();
        std::size_t relocated = 0;
        for (int i = 0; i < 64; ++i)
        {
            if (entries.size() == entries.capacity())
                relocated += entries.size();
            TerrainYieldChangeData entry(TERRAIN_PLAINS, RIVERSIDE_ONLY);
            read(entry, Xml(3, i, i + 1, -i));
            entries.push_back(entry);
        }
        assert(entries.capacity() > initialCapacity);
        assert(deletedArrays == 4 + 64 + relocated);
        for (int i = 0; i < 64; ++i)
            checkYields(entries[i], i, i + 1, -i);
        entries.erase(entries.begin());
        checkYields(entries.front(), 1, 2, -1);
        assert(deletedArrays == 4 + 64 + relocated + 1);
        entries.clear();
        assert(deletedArrays == 4 + 64 + relocated + 64);
    }
}
'''


def section(source, start, end):
    return source[source.index(start):source.index(end, source.index(start))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path,
                        default=Path(__file__).resolve().parents[2] / "CvGameCoreDLL")
    parser.add_argument("--cxx", default="g++")
    parser.add_argument("--sanitize", default="address,undefined")
    args = parser.parse_args()

    names = ["CvXMLStructs.h", "CvXMLStructs.cpp",
             "CvXMLLoadUtility.h", "CvXMLLoadUtilitySet.cpp"]
    header, impl, xml_header, xml_impl = [(args.source / name).read_text() for name in names]
    entry = section(header, "struct TerrainYieldChangeData", "// XANA: 03-15-2025")
    init_list = section(xml_header, "template <class T>\nvoid CvXMLLoadUtility::InitList(",
                        "/*\tadvc: All call locations")
    read_yields = section(xml_impl, "int CvXMLLoadUtility::SetYieldArray(",
                          "// allocate and set the feature struct")
    impl = impl[impl.index("// XANA: 03-15-2025"):]
    env = os.environ.copy()
    # Deallocation counts are checked directly, even where LeakSanitizer cannot run.
    env.setdefault("ASAN_OPTIONS", "detect_leaks=0")
    with tempfile.TemporaryDirectory() as directory:
        src = Path(directory) / "terrain-yield-ownership.cpp"
        exe = Path(directory) / "terrain-yield-ownership"
        src.write_text(PRELUDE + entry + init_list + read_yields + impl + DRIVER)
        subprocess.run([args.cxx, "-std=c++03", "-Wall", "-Wextra", "-Werror",
                        "-pedantic-errors", "-fno-exceptions",
                        "-fsanitize=" + args.sanitize, "-fno-sanitize-recover=all",
                        str(src), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, env=env)
    print("PASS: terrain yield loading, copies, rereads, vector relocation and ownership")


if __name__ == "__main__":
    main()
