"""Run the actual new info-reading blocks under C++03 with a mock XML cursor."""
from pathlib import Path
import os
import subprocess
import tempfile

here = Path(__file__).resolve().parents[2]
s = (here / 'CvGameCoreDLL/CvInfo_Civilization.cpp').read_text()
getter_and_parser = s[s.index('AttitudeTypes CvLeaderHeadInfo::getEquipmentRefuseAttitudeThreshold('):s.index('bool CvLeaderHeadInfo::read(CvXMLLoadUtility* pXML)')]
reading = s[s.index('\treadEquipmentTradeThreshold(*pXML, m_iEquipmentRefuseAttitudeThreshold,'):s.index('\tpXML->SetInfoIDFromChildXmlVal(m_iHappinessBonusRefuseAttitudeThreshold,')]
ctor = (s[s.index('m_iEquipmentRefuseAttitudeThreshold(INHERIT_EQUIPMENT_TRADE_THRESHOLD)'):s.index('\n{}', s.index('m_iEquipmentRefuseAttitudeThreshold(INHERIT_EQUIPMENT_TRADE_THRESHOLD)'))])
source = '''#include <cassert>
#include <climits>
#include <map>
#include <string>

typedef char TCHAR;
class CvString : public std::string {};
enum AttitudeTypes
{
    NO_ATTITUDE = -1, ATTITUDE_FURIOUS, ATTITUDE_ANNOYED, ATTITUDE_CAUTIOUS,
    ATTITUDE_PLEASED, ATTITUDE_FRIENDLY
};
const int MAX_SHORT = SHRT_MAX;
static int assertions;
#define FAssertMsg(expr, msg) do { if (!(expr)) { (void)(msg); ++assertions; } } while (0)

class CvXMLLoadUtility
{
public:
    std::map<std::string, std::string> strings;
    std::map<std::string, int> ints;
    bool GetChildXmlValByName(std::string& out, const char* tag, const char* fallback)
    {
        std::map<std::string, std::string>::const_iterator it = strings.find(tag);
        out = it == strings.end() ? fallback : it->second;
        return it != strings.end();
    }
    bool GetChildXmlValByName(int* out, const char* tag, int fallback)
    {
        std::map<std::string, int>::const_iterator it = ints.find(tag);
        *out = it == ints.end() ? fallback : it->second;
        return it != ints.end();
    }
};

class CvLeaderHeadInfo
{
public:
    CvLeaderHeadInfo() : ''' + ctor + ''' {}
    AttitudeTypes getEquipmentRefuseAttitudeThreshold(int, AttitudeTypes) const;
    void read(CvXMLLoadUtility*);
    enum { INHERIT_EQUIPMENT_TRADE_THRESHOLD = -2 };
    int m_iEquipmentRefuseAttitudeThreshold;
    int m_iEquipmentSingleCopyRefuseAttitudeThreshold;
    int m_iEquipmentMultipleCopiesRefuseAttitudeThreshold;
    int m_iEquipmentTradeReserve;
    int m_iEquipmentTradeSupplyPreference;
};
''' + getter_and_parser + '''
void CvLeaderHeadInfo::read(CvXMLLoadUtility* pXML)
{
''' + reading + '''}

int main()
{
    CvLeaderHeadInfo base;
    CvXMLLoadUtility xml;
    base.read(&xml);
    assert(base.getEquipmentRefuseAttitudeThreshold(0, NO_ATTITUDE) == NO_ATTITUDE);
    assert(base.getEquipmentRefuseAttitudeThreshold(2, NO_ATTITUDE) == NO_ATTITUDE);
    assert(base.getEquipmentRefuseAttitudeThreshold(1, ATTITUDE_ANNOYED) == ATTITUDE_ANNOYED);
    assert(base.getEquipmentRefuseAttitudeThreshold(2, ATTITUDE_ANNOYED) == ATTITUDE_ANNOYED);
    assert(base.m_iEquipmentTradeReserve == -1);
    assert(base.m_iEquipmentTradeSupplyPreference == 0);

    xml.strings["EquipmentRefuseAttitudeThreshold"] = "ATTITUDE_CAUTIOUS";
    xml.strings["EquipmentSingleCopyRefuseAttitudeThreshold"] = "NO_ATTITUDE";
    xml.ints["iEquipmentTradeReserve"] = 3;
    xml.ints["iEquipmentTradeSupplyPreference"] = -22;
    base.read(&xml);
    assert(base.getEquipmentRefuseAttitudeThreshold(0, NO_ATTITUDE) == ATTITUDE_CAUTIOUS);
    assert(base.getEquipmentRefuseAttitudeThreshold(1, ATTITUDE_FRIENDLY) == NO_ATTITUDE);
    assert(base.getEquipmentRefuseAttitudeThreshold(2, NO_ATTITUDE) == ATTITUDE_CAUTIOUS);
    assert(base.m_iEquipmentTradeReserve == 3);
    assert(base.m_iEquipmentTradeSupplyPreference == -22);
    assert(assertions == 0);

    CvLeaderHeadInfo leader(base);
    xml.strings.clear();
    xml.ints.clear();
    xml.strings["EquipmentMultipleCopiesRefuseAttitudeThreshold"] = "ATTITUDE_PLEASED";
    leader.read(&xml);
    assert(leader.getEquipmentRefuseAttitudeThreshold(0, NO_ATTITUDE) == ATTITUDE_CAUTIOUS);
    assert(leader.getEquipmentRefuseAttitudeThreshold(1, ATTITUDE_FRIENDLY) == NO_ATTITUDE);
    assert(leader.getEquipmentRefuseAttitudeThreshold(INT_MAX, NO_ATTITUDE) == ATTITUDE_PLEASED);
    assert(leader.m_iEquipmentTradeReserve == 3);
    assert(leader.m_iEquipmentTradeSupplyPreference == -22);
    assert(assertions == 0);

    xml.strings["EquipmentMultipleCopiesRefuseAttitudeThreshold"] = "UNIT_SETTLER";
    xml.ints["iEquipmentTradeReserve"] = SHRT_MAX + 1;
    xml.ints["iEquipmentTradeSupplyPreference"] = INT_MIN;
    leader.read(&xml);
    assert(leader.getEquipmentRefuseAttitudeThreshold(2, NO_ATTITUDE) == ATTITUDE_PLEASED);
    assert(leader.m_iEquipmentTradeReserve == 3);
    assert(leader.m_iEquipmentTradeSupplyPreference == -22);
    assert(assertions == 3);

    xml.strings["EquipmentMultipleCopiesRefuseAttitudeThreshold"] = "NONE";
    xml.ints["iEquipmentTradeReserve"] = 0;
    xml.ints["iEquipmentTradeSupplyPreference"] = +100;
    leader.read(&xml);
    assert(leader.getEquipmentRefuseAttitudeThreshold(2, ATTITUDE_CAUTIOUS) == NO_ATTITUDE);
    assert(leader.m_iEquipmentTradeReserve == 0);
    assert(leader.m_iEquipmentTradeSupplyPreference == +100);
    assert(assertions == 3);
}
'''
with tempfile.TemporaryDirectory() as temp:
    f = Path(temp) / 'info.cpp'
    f.write_text(source)
    exe = Path(temp) / 'info-test'
    subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++03', '-fno-exceptions',
                    '-Wall', '-Wextra', '-Werror', '-pedantic', '-fno-pie', '-no-pie',
                    '-fsanitize=address,undefined', str(f), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
print('Extracted C++03 leader XML configuration and tier fallback checks passed.')
