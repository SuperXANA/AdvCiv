#!/usr/bin/env python3
"""Run live target and plan code. Check the surrounding event entry points structurally."""
from pathlib import Path
import os
import subprocess
import tempfile

dll = Path(__file__).resolve().parents[2] / 'CvGameCoreDLL'
source = (dll / 'CvPlayer.cpp').read_text()
city = (dll / 'CvCity.cpp').read_text()


def section(text, start, end):
    pos = text.index(start)
    return text[pos:text.index(end, pos)]


trigger = section(source, 'bool const bSummonTrigger', 'EventTriggeredData* pTriggerData = addEventTriggered()')
assert 'nearestSummonCity(' in trigger
assert 'canTrigger(' not in trigger[trigger.index('if (bSummonTrigger)'):]
assert 'pCity == NULL && pOtherPlayerCity == NULL' in trigger
query = section(source, 'bool CvPlayer::canDoEvent(', 'void CvPlayer::applyEvent(')
assert 'kCheck.prepare(kEvent, getID(), kTriggeredData, false)' in query
assert 'kEvent.isOtherPlayerCityEffect() && (!kEvent.isCityEffect() || kEvent.isSummon())' in query
apply = section(source, 'void CvPlayer::applyEvent(', 'GC.getPythonCaller()->applyEvent(')
assert apply.count('kPlan.prepare(') == 1 and 'resolveSummonLeaderAndCiv(' not in apply
ordered = ['canDoEvent(eEvent, *pTriggeredData)', 'kPlan.prepare(kEvent, getID(), *pTriggeredData, true)',
           'if (bUpdateTrigger && kEvent.isSummon())', 'setEventOccured(', 'changeGold(',
           'kPlan.stillAvailable()', 'validSummonTargets(', 'addPlayerSimplified(',
           'acquireCityForSummonedPlayer(', 'doShowCitySplitMessageForSummonedPlayer(']
positions = [apply.index(s) for s in ordered]
assert positions == sorted(positions)
assert apply.count('acquireCityForSummonedPlayer(') == 2

stub = r'''
#include <cassert>
#include <climits>
#include <cstdlib>
#include <cstddef>
#include <vector>
typedef int PlayerTypes;
typedef int EventTriggerTypes;
typedef int LeaderHeadTypes;
typedef int CivilizationTypes;
enum { NO_PLAYER=-1, NO_LEADER=-1, NO_CIVILIZATION=-1, MAX_CIV_PLAYERS=3, ALIVE=1 };
const int MAX_INT=INT_MAX, MIN_INT=INT_MIN;
struct CvEventInfo {
    bool ours, theirs;
    bool isCityEffect()const{return ours;}
    bool isOtherPlayerCityEffect()const{return theirs;}
    static int getMinSummonCities(){return 4;}
};
struct EventTriggeredData {int m_iCityId, m_eOtherPlayer, m_iOtherPlayerCityId;};
struct CvCity {
    int owner, x, area, excluded;
    int getOwner()const{return owner;}
    int getX()const{return x;}
    int getY()const{return 0;}
    int getArea()const{return area;}
    bool isArea(int a)const{return a==area;}
    bool isBarbarian()const{return excluded==1;}
    bool isCapital()const{return excluded==2;}
    bool isGovernmentCenter()const{return excluded==3;}
    bool isAutoRaze()const{return excluded==4;}
    bool isHolyCity()const{return excluded==5;}
    bool isHeadquarters()const{return excluded==6;}
    bool isOccupation()const{return excluded==7;}
    bool isDisorder()const{return excluded==8;}
    bool isCoastal()const{return excluded==9;}
    bool isEligibleForSummon()const;
    int getTriggerValue(int)const{return isEligibleForSummon()?0:MIN_INT;}
};
struct CvPlayer {
    int count, leader, civ;
    CvCity* cities[3];
    CvCity* getCity(int id)const{return (id>=0&&id<3)?cities[id]:NULL;}
    int getNumCities()const{return count;}
    int getLeaderType()const{return leader;}
    int getCivilizationType()const{return civ;}
} players[3];
CvPlayer& GET_PLAYER(int i){assert(i>=0&&i<3);return players[i];}
#define FOR_EACH_CITY_VAR(p,k) for(int i=0;i<3;++i) for(CvCity* p=(k).cities[i];p!=NULL;p=NULL)
int plotDistance(int x,int,int other,int){return std::abs(x-other);}
template<int> struct PlayerIter {
    int i;
    PlayerIter():i(0){}
    bool hasNext()const{return i<2;}
    void operator++(){++i;}
    CvPlayer const* operator->()const{return &players[i];}
};
struct Globals {
    int slot;
    Globals const& getGame()const{return *this;}
    int getBestAvailablePlayerSlot()const{return slot;}
} GC;
// Selection math is exercised independently in summon-resolver. Count calls here.
int selections=0, queries=0;
void buildEligibleSummonCandidates(std::vector<int>&,std::vector<int>&){}
bool resolveSummonLeaderAndCiv(CvEventInfo const&,std::vector<int> const&,
        std::vector<int> const&,int& leader,int& civ,bool choose){
    if(choose){++selections;leader=7;civ=8;}
    else ++queries;
    return true;
}
'''
checks = r'''
int main(){
    CvCity home={0,0,1,0}, capital={1,1,1,2}, far={1,5,1,0}, overseas={1,2,2,0};
    players[0].cities[0]=&home;
    players[1].cities[0]=&capital;
    players[1].cities[1]=&far;
    players[1].cities[2]=&overseas;
    players[0].count=players[1].count=4;
    EventTriggeredData data={0,NO_PLAYER,-1};
    CvEventInfo own={true,false}, other={false,true}, both={true,true}, none={false,false};
    assert(validSummonTargets(own,0,data));
    assert(!validSummonTargets(none,0,data) && !validSummonTargets(both,0,data));
    assert(nearestSummonCity(players[1],home,0)==&far);
    data.m_eOtherPlayer=1; data.m_iOtherPlayerCityId=1;
    assert(validSummonTargets(both,0,data));
    for(int i=1;i<=9;++i){
        far.excluded=i;
        assert(!validSummonTargets(both,0,data) && !validSummonTargets(other,0,data));
        assert(nearestSummonCity(players[1],home,0)==NULL);
    }
    far.excluded=0;
    players[0].count=3;
    assert(validSummonTargets(other,0,data) && !validSummonTargets(both,0,data));
    players[0].count=4;players[1].count=3;
    assert(!validSummonTargets(other,0,data) && !validSummonTargets(both,0,data));
    players[1].count=4;
    data.m_eOtherPlayer=0;assert(!validSummonTargets(other,0,data));
    data.m_eOtherPlayer=3;assert(!validSummonTargets(other,0,data));
    data.m_eOtherPlayer=1;
    GC.slot=2;
    SummonPlan plan;
    far.owner=0;assert(!plan.prepare(both,0,data,true));
    far.owner=1;GC.slot=NO_PLAYER;assert(!plan.prepare(both,0,data,true));
    assert(selections==0&&queries==0);
    GC.slot=2;
    assert(plan.prepare(both,0,data,false)&&selections==0&&queries==1);
    assert(plan.prepare(both,0,data,true)&&selections==1&&plan.stillAvailable());
    GC.slot=NO_PLAYER;assert(!plan.stillAvailable());
    GC.slot=2;players[1].leader=7;assert(!plan.stillAvailable());
    players[1].leader=1;players[1].civ=8;assert(!plan.stillAvailable());
    assert(selections==1);
}
'''
code = (stub + section(city, 'bool CvCity::isEligibleForSummon()', '// XANA:') +
        section(source, 'CvCity* nearestSummonCity(', 'void doShowCitySplitMessageForSummonedPlayer(') + checks)
with tempfile.TemporaryDirectory() as directory:
    tmp = Path(directory)
    (tmp / 'check.cpp').write_text(code)
    subprocess.run(['g++', '-std=c++03', '-Wall', '-Wextra', '-Werror', '-pedantic',
                    '-fsanitize=address,undefined', '-no-pie', str(tmp / 'check.cpp'),
                    '-o', str(tmp / 'check')], check=True)
    subprocess.run([str(tmp / 'check')], check=True, env=dict(
        os.environ, ASAN_OPTIONS='detect_leaks=0', UBSAN_OPTIONS='halt_on_error=1'))
print('Live target, nearest-city and plan checks passed. Trigger and event ordering verified structurally.')
