#!/usr/bin/env python3
"""Exercise extracted Dynamic Rank score, counter and cache code with game stand-ins."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
source = (root / 'CvGameCoreDLL/CvPlayerAI.cpp').read_text()
def body_end(text, opening):
    depth = 1
    end = opening + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return end


def extract(signature):
    start = source.index(signature)
    return source[start:body_end(source, source.index('{', start))]


helpers_start = source.index('static int const SHARE_RELATIVE_PROGRESS_SCALE')
method_start = source.index('__int64 CvPlayerAI::AI_getShareRelativeProgressAttitude(')
helpers = source[helpers_start:method_start]
method = extract('__int64 CvPlayerAI::AI_getShareRelativeProgressAttitude(')
counter_change = extract('void CvPlayerAI::AI_changeShareRelativeProgressCounter(')

update_attitude = extract('void CvPlayerAI::AI_updateAttitude(PlayerTypes')
war_update = update_attitude[update_attitude.index('__int64 iFinalAttitude'):]
war_update = war_update[:war_update.index('// <advc.130e>')]
# XANA: 12-07-2026 Show Dynamic Rank in the attitude breakdown (ChatGPT)
war_ceiling = extract('__int64 CvPlayerAI::AI_getWarAttitude(')
# XANA: 12-07-2026 Show Dynamic Rank in the attitude breakdown (ChatGPT)

do_counter = extract('void CvPlayerAI::AI_doCounter()')
delay = do_counter[do_counter.index('__int64 const iShareProgressDivisor'):]
delay = delay[:delay.index('// XANA:')]
counter_update = do_counter[do_counter.index('int iAttitudeDiv = kPersonality.getBonusTradeAttitudeDivisor();'):]
outer_block = counter_update.index('	if (iAttitudeDiv > 0)')
bonus_opening = counter_update.index('{', outer_block)
bonus_end = body_end(counter_update, bonus_opening)
# Keep the real outer branch and its rank successor. Model the baseline bonus
# body as a recorded call so we can test the order and number of calls.
counter_update = counter_update[:bonus_opening + 1] + ' kOurTeam.updateBonusTrade(); ' + counter_update[bonus_end - 1:]
counter_update = counter_update[:counter_update.index('for (PlayerIter<MAJOR_CIV,KNOWN_TO>')]
counter_update = counter_update[:counter_update.rindex('}')]

prefix = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <stdint.h>
#include <cstdlib>
#include <cmath>
#include <iostream>
#include <string>
#define __int64 int64_t
#define FAssert(expr) assert(expr)
#define FAssertMsg(expr, unused) assert(expr)
#define GET_TEAM(unused) kOurTeam
#define TEAMID(player) (player)
int const MAX_INT = INT_MAX;
int const MAX_PLAYERS = 2;
typedef int PlayerTypes;
typedef int AttitudeTypes;
int64_t nearest(long double x)
{
    return static_cast<int64_t>(x >= 0 ? std::floor(x + 0.5L) : std::ceil(x - 0.5L));
}
struct scaled {
    int raw;
    double getDouble() const { return raw / 2048.0; }
};
struct CvLeaderHeadInfo {
    int divisor,threshold,base,limit,bonusDivisor;
    int getShareRelativeProgressAttitudeChangeDivisor()const{return divisor;}
    int getShareRelativeProgressCooperationAttitudeThreshold()const{return threshold;}
    int getShareRelativeProgressAttitudeChange()const{return base;}
    int getShareRelativeProgressAttitudeChangeLimit()const{return limit;}
    int getBonusTradeAttitudeDivisor()const{return bonusDivisor;}
};
struct CvGame {
    int count,our,their;
    int getPlayerRank(int p)const{return p==0?our:their;}
    int getCivPlayersEverAlive()const{return count;}
};
struct Globals {
    CvLeaderHeadInfo info;CvGame game;
    CvLeaderHeadInfo const& getInfo(int)const{return info;}
    CvGame const& getGame()const{return game;}
} GC;
struct Team {
    bool atWar;
    int meeting;
    mutable std::string calls;
    bool isAtWar(int) const { return atWar; }
    int AI_getHasMetCounter(int) const { return meeting; }
    void updateBonusTrade() const { calls += 'B'; }
    int AI_randomCounterChange() const { calls += 'R'; return 2; }
};
// XANA: 12-07-2026 Show Dynamic Rank in the attitude breakdown (ChatGPT)
// The extracted war ceiling reads this fixture through GET_TEAM.
Team kOurTeam;
struct CvPlayerAI {
    int counter;
    int warTerm;
    int m_aiAttitude[MAX_PLAYERS];
    int getPersonalityType()const{return 0;}
    int getID()const{return 0;}
    int getTeam()const{return getID();}
    __int64 AI_getAttitudeFromValue(__int64 x)const{return x;}
    int AI_getShareRelativeProgressCounter(int)const{return counter;}
    void AI_setShareRelativeProgressCounter(int, int value) { counter = value; }
    void AI_changeShareRelativeProgressCounter(PlayerTypes, int);
    __int64 AI_getShareRelativeProgressAttitude(PlayerTypes,__int64)const;
    int AI_getWarAttitude(PlayerTypes) const { return kOurTeam.atWar ? warTerm : 0; }
    __int64 AI_getWarAttitude(PlayerTypes, __int64) const;
    void updateAttitudeFixture(PlayerTypes, int, Team const&);
    void doCounterFixture(PlayerTypes, Team const&, scaled);
};
// XANA: 12-07-2026 Show Dynamic Rank in the attitude breakdown (ChatGPT)
int64_t reference(int attitude,int counter) {
    CvLeaderHeadInfo const& p=GC.info;CvGame const& g=GC.game;
    if(p.divisor==0||p.threshold<=0||attitude<=p.threshold||g.count<=1||
       g.our*p.threshold<g.count||g.their*p.threshold<g.count)return 0;
    // Independent long-double reference, quantized at the documented 2048-scale operation boundaries.
    long double rank=nearest(2048.0L*(g.our+g.their)/(2*(g.count-1)))/2048.0L;
    long double duration=nearest(2048.0L*counter/p.divisor)/2048.0L;
    long double contribution=nearest(2048.0L*(rank-0.5L)*duration)/2048.0L;
    int64_t value=nearest(p.base+contribution);
    int64_t limit=p.limit;
    if (limit < 0)
        limit = -limit;
    return limit == 0 ? value : std::max(-limit, std::min(limit, value));
}
'''
main = r'''
int main(){
    CvPlayerAI unit;GC.info.divisor=2;GC.info.threshold=2;GC.info.base=0;GC.info.limit=0;
    GC.game.count=6;GC.game.our=3;GC.game.their=4;unit.counter=20;
    assert(unit.AI_getShareRelativeProgressAttitude(1,4)==2);
    GC.game.our=4;GC.game.their=5;unit.counter=3;
    assert(unit.AI_getShareRelativeProgressAttitude(1,4)==1);
    int players[]={2,3,6,12,18},divisors[]={-7,-2,0,2,7},counters[]={0,1,3,8,20,101};
    int attitudes[]={0,3,4},bases[]={-3,0,3},limits[]={-4,0,4};
    unsigned long cases=0;
    for(int n=0;n<5;++n)for(int a=0;a<players[n];++a)for(int b=0;b<players[n];++b){
        if(a==b)continue;
        GC.game.count=players[n];GC.game.our=a;GC.game.their=b;
        for(int t=-1;t<=4;++t)for(int at=0;at<3;++at)for(int d=0;d<5;++d)
        for(int c=0;c<6;++c)for(int bs=0;bs<3;++bs)for(int lim=0;lim<3;++lim){
            GC.info.threshold=t;GC.info.divisor=divisors[d];GC.info.base=bases[bs];GC.info.limit=limits[lim];unit.counter=counters[c];
            assert(unit.AI_getShareRelativeProgressAttitude(1,attitudes[at])==reference(attitudes[at],unit.counter));++cases;
        }
    }
    GC.info.divisor=2;GC.info.threshold=2;GC.game.our=0;GC.game.their=0;
    for(int n=0;n<=1;++n){GC.game.count=n;assert(unit.AI_getShareRelativeProgressAttitude(1,4)==0);++cases;}
    assert(cases==2313362UL);
    int const extremeDivisors[] = {INT_MIN, -1024, -1, 0, 1, 1024, INT_MAX};
    int const extremeBases[] = {INT_MIN, -1048576, 0, 1048576, INT_MAX};
    int const extremeLimits[] = {INT_MIN, -1, 0, 1, INT_MAX};
    int const extremeCounters[] = {1, 1023, 1048575, INT_MAX};
    GC.game.count=6;GC.game.our=4;GC.game.their=5;GC.info.threshold=2;
    unsigned long extremeCases = 0;
    for (unsigned d = 0; d < sizeof(extremeDivisors) / sizeof(int); ++d)
    for (unsigned b = 0; b < sizeof(extremeBases) / sizeof(int); ++b)
    for (unsigned l = 0; l < sizeof(extremeLimits) / sizeof(int); ++l)
    for (unsigned c = 0; c < sizeof(extremeCounters) / sizeof(int); ++c)
    {
        GC.info.divisor = extremeDivisors[d];GC.info.base = extremeBases[b];
        GC.info.limit = extremeLimits[l];unit.counter = extremeCounters[c];
        assert(unit.AI_getShareRelativeProgressAttitude(1, 4) == reference(4, unit.counter));
        ++extremeCases;
    }

    Team team;
    team.atWar = false;
    team.meeting = 0;
    GC.info.divisor = 1;GC.info.limit = 0;GC.info.base = INT_MAX;unit.counter = INT_MAX;
    unit.warTerm = 0;
    unit.updateAttitudeFixture(1, 4, team);
    assert(unit.m_aiAttitude[1] == 100);
    unit.warTerm = -3;
    team.atWar = true;
    unit.updateAttitudeFixture(1, 4, team);
    assert(unit.m_aiAttitude[1] == 0);
    GC.info.base = INT_MIN;
    unit.updateAttitudeFixture(1, 4, team);
    assert(unit.m_aiAttitude[1] == -100);
    GC.info.divisor = 0;
    unit.updateAttitudeFixture(1, 4, team);
    assert(unit.m_aiAttitude[1] == 0);

    scaled decay = {2020};
    team.meeting = 10;
    GC.info.bonusDivisor = 4;GC.info.divisor = 2;unit.counter = 100;
    unit.doCounterFixture(1, team, decay);
    assert(team.calls == "BR" && unit.counter == 102);
    team.calls.clear();
    GC.info.bonusDivisor = 0;
    unit.doCounterFixture(1, team, decay);
    assert(team.calls == "R" && unit.counter == 104);
    team.calls.clear();
    team.meeting = 4;
    unit.doCounterFixture(1, team, decay);
    assert(team.calls.empty() && unit.counter == 102);
    GC.info.divisor = 0;
    unit.doCounterFixture(1, team, decay);
    assert(team.calls.empty() && unit.counter == 102);
    GC.info.divisor = INT_MIN;
    GC.info.bonusDivisor = 4;
    team.meeting = INT_MAX;
    unit.counter = INT_MAX;
    unit.doCounterFixture(1, team, decay);
    assert(team.calls == "B" && unit.counter == INT_MAX * static_cast<int64_t>(2020) / 2048);
    team.calls.clear();
    GC.info.divisor = INT_MAX;
    unit.doCounterFixture(1, team, decay);
    assert(team.calls == "B");
    team.calls.clear();
    GC.info.divisor = 1;
    unit.counter = INT_MAX;
    unit.doCounterFixture(1, team, decay);
    assert(team.calls == "BR" && unit.counter == INT_MAX);
    unit.counter = 3;
    unit.AI_changeShareRelativeProgressCounter(1, -3);
    assert(unit.counter == 0);

    std::cout << cases << " ordinary and " << extremeCases
              << " signed-edge score cases passed. War, counter and RNG order checks passed.\n";
}
'''
with tempfile.TemporaryDirectory() as directory:
    p = Path(directory)
    war_fixture = """
// XANA: 12-07-2026 Show Dynamic Rank in the attitude breakdown (ChatGPT)
void CvPlayerAI::updateAttitudeFixture(PlayerTypes ePlayer, int iAttitude, Team const& team)
{
    kOurTeam = team;
// XANA: 12-07-2026 Show Dynamic Rank in the attitude breakdown (ChatGPT)
""" + war_update + "\n}"
    counter_fixture = """
void CvPlayerAI::doCounterFixture(PlayerTypes ePlayer, Team const& kOurTeam, scaled rDecayFactor)
{
    CvGame const& kGame = GC.getGame();
    CvLeaderHeadInfo const& kPersonality = GC.getInfo(getPersonalityType());
    CvPlayerAI kPlayer;
    int const iTotalPlayers = kGame.getCivPlayersEverAlive();
    int const eCooperationAttitudeThreshold = kPersonality.getShareRelativeProgressCooperationAttitudeThreshold();
    bool const bWeAreDoingBadly = kGame.getPlayerRank(getID()) * eCooperationAttitudeThreshold >= iTotalPlayers;
""" + delay + """
    for (int pair = 0; pair < 1; ++pair)
    {
""" + counter_update + "\n    }\n}"
    # XANA: 12-07-2026 Show Dynamic Rank in the attitude breakdown (ChatGPT)
    (p/'check.cpp').write_text('\n'.join((prefix, helpers, method, counter_change, war_ceiling, war_fixture,
                                         counter_fixture, main)))
    # XANA: 12-07-2026 Show Dynamic Rank in the attitude breakdown (ChatGPT)
    subprocess.run(['g++','-std=c++03','-Wall','-Wextra','-Werror','-pedantic',
                    '-fno-exceptions','-fsanitize=address,undefined','-g',str(p/'check.cpp'),'-o',str(p/'check')],check=True)
    subprocess.run([str(p/'check')],check=True,env=dict(os.environ,
                   ASAN_OPTIONS='detect_leaks=0',UBSAN_OPTIONS='halt_on_error=1'))
