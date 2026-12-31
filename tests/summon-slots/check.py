import subprocess, tempfile, os
from pathlib import Path
import xml.etree.ElementTree as ET

dll=Path(__file__).resolve().parents[2]/'CvGameCoreDLL'

defines=ET.parse(dll.parent/'Assets/XML/GlobalDefines_advc.xml').getroot()
values=[node.findtext('{*}iDefineIntVal') for node in defines
        if node.findtext('{*}DefineName')=='SUMMON_RESERVED_PLAYER_SLOTS']
assert values==['4'], values
assert 'MAX_CIV_PLAYERS = 25,' in (dll/'CvEnums.h').read_text()

def body(f,signature):
    s=(dll/f).read_text()
    a=s.index(signature)
    b=s.index('{',a)+1
    d=1
    while d:
        d+=(s[b]=='{')-(s[b]=='}')
        b+=1
    return s[a:b]
reserved=body('CvGame.cpp','bool CvGame::isReservedSummonSlot(')
slot=body('CvGame.cpp','PlayerTypes CvGame::getBestAvailablePlayerSlot()')
split=body('CvPlayer.cpp','PlayerTypes CvPlayer::getSplitEmpirePlayer(')
add=body('CvGame.cpp','void CvGame::addPlayerSimplified(')
city=body('CvCity.cpp','bool CvCity::isEligibleForSummon()')
cached=body('CvAgents.cpp','void insertIntoVector(')
mac=(dll/'EnumTraits.h').read_text()
mac=mac[mac.index('#define FOR_EACH_ENUM(TypeName)'):mac.index('// With a 2nd argument')]
pre=r'''
#include <vector>
#include <cassert>
#include <iostream>
#include <climits>
#include <cstring>
#define FAssert assert
enum PlayerTypes{ NO_PLAYER=-1, P0, P1, P2, P3, MAX_CIV_PLAYERS=SLOT_COUNT, BARBARIAN_PLAYER=MAX_CIV_PLAYERS };
enum CivPlayerTypes{ NO_CIV_PLAYER=-1,NUM_CIV_PLAYER_TYPES=MAX_CIV_PLAYERS };
enum TeamTypes{ NO_TEAM=-1, T0, T1, T2, T3, MAX_CIV_TEAMS=MAX_CIV_PLAYERS };
enum SlotStatus{SS_OPEN,SS_COMPUTER,SS_CLOSED,SS_TAKEN};
enum {ANY_AGENT_STATUS,MEMBER_OF,MAJOR_CIV,EVER_ALIVE};
struct CvArea{};
struct Capital{bool isArea(CvArea const&)const{return true;}};
typedef int LeaderHeadTypes;
typedef int CivilizationTypes;
template<typename T>struct enum_traits {static int length(){return MAX_CIV_PLAYERS;}};
struct CvPlayer {
    PlayerTypes id;
    PlayerTypes getID()const{return id;}
    PlayerTypes getSplitEmpirePlayer(CvArea const&)const;
    bool hasCapital()const{return alive;}
    Capital const* getCapital()const{static Capital city;return &city;}
    bool alive, human, disabled, minor, ever, pending;
    TeamTypes team;
    PlayerTypes parent;
    int cities;
    bool isAlive()const{return alive;}
    bool isInitializingSummon()const{return pending;}
    bool isHuman()const{return human;}
    bool isHumanDisabled()const{return disabled;}
    bool isMinorCiv()const{return minor;}
    bool isEverAlive()const{return ever;}
    int getNumCities()const{return cities;}
    TeamTypes getTeam() const{return team;}
    PlayerTypes getParent()const{return parent;}
} players[MAX_CIV_PLAYERS+1];
CvPlayer& GET_PLAYER(PlayerTypes p){assert(p>=P0&&p<=BARBARIAN_PLAYER);return players[p];}
struct CvTeam{bool alive;int members;bool isAlive()const{return alive;}} teams[MAX_CIV_TEAMS];
CvTeam& GET_TEAM(TeamTypes t){assert(t>=T0&&t<MAX_CIV_TEAMS);return teams[t];}
template<int A=ANY_AGENT_STATUS,int B=0>struct PlayerIter{
    int i;
    PlayerIter():i(0){}
    bool hasNext(){
        while(i<MAX_CIV_PLAYERS && ((A==MAJOR_CIV && !players[i].alive) ||
              (A==EVER_ALIVE && !players[i].ever))) ++i;
        return i<MAX_CIV_PLAYERS;
    }
    void operator++(){++i;}
    CvPlayer* operator->()const{return &players[i];}
    static int count(TeamTypes t){return GET_TEAM(t).members;}
};
struct CvGame;
struct Globals{
    SlotStatus s[MAX_CIV_PLAYERS+1]; Globals& getInitCore(){return *this;}SlotStatus getSlotStatus(PlayerTypes p){return s[p];}
    int reserved;
    bool missing;
    CvGame* game;
    CvGame& getGame(){return *game;}
    Globals* getDefinesVarSystem(){return this;}
    bool GetValue(const char* key,int& value){
        assert(std::strcmp(key,"SUMMON_RESERVED_PLAYER_SLOTS")==0);
        if(missing)return false;
        value=reserved;
        return true;
    }
}GC;
struct CvGame{
    int playerCount,teamCount;
    bool isReservedSummonSlot(PlayerTypes)const;
    PlayerTypes getBestAvailablePlayerSlot()const;
    void addPlayerSimplified(PlayerTypes,LeaderHeadTypes,CivilizationTypes);
    void addPlayer(PlayerTypes,LeaderHeadTypes,CivilizationTypes){changeCivPlayersEverAlive(1);changeCivTeamsEverAlive(1);}
    void changeCivPlayersEverAlive(int i){playerCount+=i;assert(playerCount>=0&&playerCount<=4);}
    void changeCivTeamsEverAlive(int i){teamCount+=i;assert(teamCount>=0&&teamCount<=4);}
};
struct CvEventInfo{static int getMinSummonCities(){return 4;}};
struct CvCity{
    int flags; PlayerTypes owner;
    PlayerTypes getOwner()const{return owner;}
    bool isEligibleForSummon()const;
'''
for i, prop in enumerate('Barbarian Capital GovernmentCenter AutoRaze HolyCity Headquarters Occupation Disorder Coastal'.split()):
    pre+= 'bool is%s()const{return (flags & %d)!=0;}\n'%(prop,1<<i)
pre+='''};
struct Agent{int id;int getID()const{return id;}};
typedef Agent AgentType;
'''
check=r'''
int main(){
    CvGame g={4,4};
    GC.game=&g;
    for (int i=0;i<4;++i) {
        GC.s[i]=SS_COMPUTER;teams[i].members=1;
        players[i].id=(PlayerTypes)i;
        players[i].parent=NO_PLAYER;players[i].team=(TeamTypes)i;
        players[i].ever=true;
    }
    CvArea area;
    CvPlayer& founder=players[0];
    founder.alive=true;
    for(int i=1;i<4;++i){
        GC.s[i]=SS_CLOSED;players[i].ever=false;
    }
    GC.missing=true;
    assert(g.isReservedSummonSlot(P1) && !g.isReservedSummonSlot(BARBARIAN_PLAYER));
    assert(!g.isReservedSummonSlot(NO_PLAYER) && founder.getSplitEmpirePlayer(area)==NO_PLAYER);
    GC.missing=false;
    GC.reserved=INT_MIN;
    assert(g.getBestAvailablePlayerSlot()==P1 && founder.getSplitEmpirePlayer(area)==P1);
    GC.reserved=INT_MAX;
    assert(g.getBestAvailablePlayerSlot()==P1 && founder.getSplitEmpirePlayer(area)==NO_PLAYER);
    GC.reserved=2;
    assert(g.getBestAvailablePlayerSlot()==P2 && founder.getSplitEmpirePlayer(area)==P1);
    GC.s[2]=SS_COMPUTER;
    assert(!g.isReservedSummonSlot(P2) && g.getBestAvailablePlayerSlot()==P3);
    players[2].ever=players[2].alive=true;
    assert(g.getBestAvailablePlayerSlot()==P3 && founder.getSplitEmpirePlayer(area)==P1);
    players[3].ever=players[3].alive=true;GC.s[3]=SS_COMPUTER;
    assert(g.getBestAvailablePlayerSlot()==P1 && founder.getSplitEmpirePlayer(area)==P1);
    players[1].ever=players[1].alive=true;GC.s[1]=SS_COMPUTER;
    assert(g.getBestAvailablePlayerSlot()==NO_PLAYER && founder.getSplitEmpirePlayer(area)==NO_PLAYER);
    players[2].alive=false;GC.s[2]=SS_CLOSED;
    assert(!g.isReservedSummonSlot(P2) && g.getBestAvailablePlayerSlot()==P2);
    assert(founder.getSplitEmpirePlayer(area)==NO_PLAYER);
    founder.human=true;
    assert(founder.getSplitEmpirePlayer(area)==P2);
    players[2].pending=true;
    assert(founder.getSplitEmpirePlayer(area)==NO_PLAYER && g.getBestAvailablePlayerSlot()==NO_PLAYER);
    players[2].pending=founder.human=false;
    GC.reserved=0;
    for(int i=0;i<4;++i){players[i].alive=false;GC.s[i]=SS_COMPUTER;}
    std::cout<<"PASS summon priority, colony allocation, consumption, reuse, XML bounds and missing define\n";
    assert(g.getBestAvailablePlayerSlot()==P0);
    players[2].ever=false;GC.s[2]=SS_CLOSED;
    assert(g.getBestAvailablePlayerSlot()==P2);
    for(int m=0;m<2048;++m){
        players[2].pending=(m&1024)!=0;
        GC.s[2]=(m&1?SS_OPEN:m&2?SS_TAKEN:SS_CLOSED);
        players[2].alive=(m&4)!=0;
        players[2].human=(m&8)!=0;
        players[2].disabled=(m&16)!=0;
        players[2].minor=(m&32)!=0;
        players[2].team=(m&64?NO_TEAM:m&128?MAX_CIV_TEAMS:T2);
        teams[2].alive=(m&256)!=0;
        teams[2].members=(m&512?2:1);
        assert(g.getBestAvailablePlayerSlot()==(m==0?P2:P0));
    }
    players[0].alive=players[1].alive=players[3].alive=true;
    assert(g.getBestAvailablePlayerSlot()==NO_PLAYER);
    g.addPlayerSimplified(P0,0,0);assert(g.playerCount==4&&g.teamCount==4);
    g.playerCount=g.teamCount=3;players[0].parent=P1;g.addPlayerSimplified(P0,0,0);assert(g.playerCount==4&&g.teamCount==4);
    g.playerCount=g.teamCount=3;players[0].parent=NO_PLAYER;players[0].ever=false;g.addPlayerSimplified(P0,0,0);assert(g.playerCount==4&&g.teamCount==4);
    CvCity city={0,NO_PLAYER};assert(!city.isEligibleForSummon());
    for(int f=0;f<512;++f)for(int n=0;n<7;++n)for(int p=0;p<4;++p){
        city.flags=f;city.owner=static_cast<PlayerTypes>(p);players[p].cities=n;
        assert(city.isEligibleForSummon()==(f==0 && n>=4));
    }
    std::vector<Agent*> cache;
    Agent a[]={ {0},{1},{2},{3} };
    for(int repeat=0;repeat<100;++repeat)for(int n=3;n>=0;--n)insertIntoVector(cache,&a[n],false);
    assert(cache.size()==4);
    for(int n=0;n<4;++n)assert(cache[n]==&a[n]);
    std::cout<<"PASS 2048 slot exclusion cases, 14336 city cases, 3 counter transitions and 100 idempotent cache cycles\n";
}
'''
# Compile the same production selectors at the real DLL capacity, independently
# of the four-player exclusion and counter tests above.
rosters=r'''
#include <algorithm>
void setup(int starting){
    for(int i=0;i<MAX_CIV_PLAYERS;++i){
        CvPlayer& p=players[i];
        p.id=static_cast<PlayerTypes>(i);
        p.parent=NO_PLAYER;
        p.team=static_cast<TeamTypes>(i);
        p.alive=p.ever=teams[i].alive=(i<starting);
        teams[i].members=1;
        GC.s[i]=(p.alive?SS_COMPUTER:SS_CLOSED);
    }
}
void enter(int i){
    assert(!players[i].ever && GC.s[i]==SS_CLOSED);
    players[i].ever=players[i].alive=teams[i].alive=true;
    GC.s[i]=SS_COMPUTER;
}
int main(){
    CvArea area;
    CvGame g={0,0};
    GC.game=&g;
    CvPlayer& founder=players[0];
    int cases=0;
    for(int start=1;start<=25;++start)for(int n=-1;n<=26;++n){
        const int free=25-start, protectedCount=std::min(free,std::max(0,n));
        for(int human=0;human<=1;++human){
            setup(start);
            founder.human=(human!=0);
            GC.reserved=n;
            // Use up the protected slots first. The colony pool must stay fixed.
            for(int i=25-protectedCount;i<25;++i){
                assert(g.getBestAvailablePlayerSlot()==i);
                assert(founder.getSplitEmpirePlayer(area)==(free>protectedCount?start:-1));
                enter(i);
            }
            // Now the two allocators share the same ordinary unused slots.
            for(int i=start;i<25-protectedCount;++i){
                assert(founder.getSplitEmpirePlayer(area)==i && g.getBestAvailablePlayerSlot()==i);
                enter(i);
            }
            assert(g.getBestAvailablePlayerSlot()==NO_PLAYER && founder.getSplitEmpirePlayer(area)==NO_PLAYER);
            ++cases;
        }
    }
    // Colonies go first. Teams 21 and 22 temporarily fail the summon safety checks.
    setup(18);
    GC.missing=true;
    for(int i=18;i<=20;++i){
        assert(founder.getSplitEmpirePlayer(area)==i && g.getBestAvailablePlayerSlot()==21);
        enter(i);
    }
    assert(founder.getSplitEmpirePlayer(area)==NO_PLAYER);
    teams[21].members=2;
    teams[22].alive=true;
    assert(g.getBestAvailablePlayerSlot()==23);
    teams[21].members=1;
    teams[22].alive=false;
    GC.s[21]=SS_OPEN;
    GC.s[22]=SS_TAKEN;
    assert(!g.isReservedSummonSlot(players[21].id) && !g.isReservedSummonSlot(players[22].id));
    assert(g.getBestAvailablePlayerSlot()==23);
    GC.s[21]=GC.s[22]=SS_CLOSED;
    for(int i=21;i<=24;++i){
        assert(g.getBestAvailablePlayerSlot()==i);
        enter(i);
    }
    assert(g.getBestAvailablePlayerSlot()==NO_PLAYER);
    std::cout<<"PASS "<<cases<<" 25-slot allocation sequences plus colonies-first and unsafe-team controls\n";
}
'''
for capacity,driver in [(4,check),(25,rosters)]:
    with tempfile.TemporaryDirectory() as d:
        cpp=Path(d,'test.cpp')
        cpp.write_text('\n'.join([pre,cached,mac,reserved,slot,split,city,add,driver]))
        subprocess.run(['g++','-DSLOT_COUNT='+str(capacity),'-std=c++03','-Wall','-Wextra','-Werror','-pedantic','-no-pie','-fsanitize=address,undefined',str(cpp),'-o',d+'/test'],check=True)
        subprocess.run([d+'/test'],env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0',UBSAN_OPTIONS='halt_on_error=1'),check=True)
