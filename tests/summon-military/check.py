#!/usr/bin/env python3
"""Exercise current summon helpers, API wrappers and the real read-only plot walker."""
import os
from pathlib import Path
import subprocess
import tempfile

dll = Path(__file__).resolve().parents[2] / 'CvGameCoreDLL'
player = (dll / 'CvPlayer.cpp').read_text()
unit = (dll / 'CvUnit.h').read_text()


def body(source, signature):
    start = source.index(signature)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


wrappers = '\n'.join(body(unit, 'bool ' + name + '() const')
                     for name in ['isFound', 'isGreatPerson', 'isHero'])
helpers = '\n'.join(body(player, signature) for signature in [
    'bool canDefectToSummonedPlayer(',
    'void collectSummonDefectors(',
    'CvCity* getSummonedPlayerCity(',
    'void defectUnitToPlayer(',
    'void doWorldMilitaryUnitBreachforSummonedPlayer(',
    'void acquireCityForSummonedPlayer('])

stubs = r'''
#include <algorithm>
#include <cassert>
#include <cstddef>
#include <iostream>
#include <vector>
#define CONCATVARNAME(a,b) a##b
#include "LinkedListTraversal.h"

typedef int PlayerTypes;
typedef int UnitTypes;
enum { NO_PLAYER=-1, NO_UNIT=-1, GUARD=7, DEFECTOR=8 };
struct IDInfo { PlayerTypes eOwner; int iID; };
template<class T> struct CLLNode { T m_data; CLLNode* next; };
template<class T> struct CLinkList {
    static CLLNode<T> const* static_next(CLLNode<T> const* n) { return n->next; }
};
enum { GOLD=1, FOUNDER=2, HERO=4, CARGO=8, LOADED=16, DEAD=32, DELAY=64, COMBAT=128 };
struct CvUnitInfo {
    int flags;
    bool isGoldenAge() const { return (flags & GOLD)!=0; }
    bool isFound() const { return (flags & FOUNDER)!=0; }
    bool isHero() const { return (flags & HERO)!=0; }
};
struct CvUnit {
    IDInfo id;
    CvUnitInfo info;
    CvUnitInfo const* m_pUnitInfo;
    bool alive;
    int type, xp, damage, level;
    CvUnit():m_pUnitInfo(&info),alive(true),type(DEFECTOR),xp(0),damage(0),level(0) {
        id.eOwner=0; id.iID=0; info.flags=0;
    }
    // Use the DLL's actual CvUnit forwarding methods, including bGoldenAge.
    @WRAPPERS@
    bool isCargo() const { return (info.flags & CARGO)!=0; }
    bool hasCargo() const { return (info.flags & LOADED)!=0; }
    bool isDead() const { return (info.flags & DEAD)!=0; }
    bool isDelayedDeath() const { return (info.flags & DELAY)!=0; }
    bool isInCombat() const { return (info.flags & COMBAT)!=0; }
    int getOwner() const { return id.eOwner; }
    IDInfo getIDInfo() const { return id; }
    int getUnitType() const { return type; }
    int getExperience() const { return xp; }
    int getDamage() const { return damage; }
    int getLevel() const { return level; }
    void setExperience(int value) { xp=value; }
    void setDamage(int value,int) { damage=value; }
    void setLevel(int value) { level=value; }
    void kill(bool delay) { assert(!delay && alive && !hasCargo()); alive=false; }
};
CvUnit* roster[16];
CvUnit* getUnit(IDInfo id) {
    CvUnit* u=roster[id.iID];
    return u && u->alive && u->getOwner()==id.eOwner ? u : NULL;
}
int rollValue, randomCalls;
int SyncRandNum(int bound) { assert(bound==100); ++randomCalls; return rollValue; }
struct CvEventInfo {
    int create, defect;
    mutable int reads;
    int getSummonUnitCreateChance() const {return create;}
    int getSummonUnitDefectChance() const {++reads; return defect;}
};
struct CvPlot;
struct CvCity {
    int owner, population, guard;
    CvPlot* tile;
    int getOwner() const { return owner; }
    int getPopulation() const { return population; }
    int getConscriptUnit() const { assert(owner==2); return guard; }
    CvPlot* plot() { return tile; }
};
struct CvPlot {
    CvCity city;
    CvCity* current;
    CLLNode<IDInfo> nodes[16];
    int count;
    mutable int iterations;
    CvPlot():current(&city),count(0),iterations(0) {
        city.owner=2; city.population=2; city.guard=GUARD; city.tile=this;
    }
    void add(CvUnit& u, int owner, int flags) {
        u.id.iID=count; u.id.eOwner=owner; u.info.flags=flags;
        roster[count]=&u;
        if (count>0) nodes[count-1].next=&nodes[count];
        nodes[count].m_data=u.id; nodes[count].next=NULL; ++count;
    }
    CLLNode<IDInfo>* headUnitNode() const {
        ++iterations; return count ? const_cast<CLLNode<IDInfo>*>(nodes) : NULL;
    }
    CvCity* getPlotCity() const { return current; }
    int getX() const {return 11;}
    int getY() const {return 13;}
};
enum TransferMode { BUMP, REMOVE, RELOAD, LOST_CITY, WRONG_OWNER, CALLBACK };
struct CvPlayer {
    CvUnit created[32];
    int total, guards, diffusion, era;
    bool fail;
    TransferMode mode;
    CvPlayer():total(0),guards(0),diffusion(0),era(0),fail(false),mode(BUMP){}
    int getID() const {return 2;}
    CvUnit* initUnit(int type,int x,int y) {
        assert((type==GUARD || type==DEFECTOR) && x==11 && y==13);
        if (fail) return NULL;
        if (mode==CALLBACK) roster[0]->info.flags=HERO;
        if (type==GUARD) ++guards;
        CvUnit& u=created[total++]; u.id.eOwner=getID(); u.type=type;
        return &u;
    }
    void acquireCity(CvCity* old,bool conquest,bool trade,bool refresh,bool peace,bool freeCity) {
        assert(!conquest && trade && refresh && !peace && freeCity);
        CvPlot& p=*old->plot();
        assert(p.iterations==1); // snapshot before invalidating move
        p.count=0; // the garrison has been displaced
        if (mode==REMOVE) roster[0]=NULL;
        if (mode==RELOAD) roster[0]->info.flags=LOADED;
        if (mode==WRONG_OWNER) p.city.owner=1;
        p.current=(mode==LOST_CITY ? NULL : &p.city);
    }
};
void doWorldTechDiffusionForSummonedPlayer(CvPlayer& p,int owner) {
    assert(p.total==0 && owner==0); ++p.diffusion;
}
int calculateMedianEraOfMajorCivs() { return 3; }
void grantCheapestTechsToReachEra(CvPlayer& p,int era) {
    assert(p.diffusion==1 && p.total==0 && era==3); ++p.era;
}
'''
checks = r'''
int main() {
    int const populations[]={0,1,2,3,4,7,10};
    int const capacities[]={1,1,1,1,2,3,5};
    int const chances[]={0,1,50,100}, owners[]={NO_PLAYER,0,1,3}, rolls[]={0,49,99};
    int cases=0;
    for (int pop=0;pop<7;++pop) for (int create=0;create<4;++create)
    for (int defect=0;defect<4;++defect) for (int owner=0;owner<4;++owner)
    for (int roll=0;roll<3;++roll) {
        CvPlot plot; plot.city.population=populations[pop];
        CvUnit units[16];
        for (int i=0;i<16;++i) plot.add(units[i],i/4,i%4);
        CvEventInfo e={chances[create],chances[defect],0}; CvPlayer p;
        rollValue=rolls[roll]; randomCalls=0;
        std::vector<IDInfo> selected;
        collectSummonDefectors(e,plot,owners[owner],selected);
        doWorldMilitaryUnitBreachforSummonedPlayer(e,plot,p,selected);
        bool check=owner!=0 && e.defect>0;
        bool transfer=check && rollValue<e.defect;
        int guards=e.create>0 ? 1+(capacities[pop]-1)*(rollValue<e.create) : 0;
        assert(p.guards==guards && p.total==guards+int(transfer));
        assert(randomCalls==int(check)+(e.create>0?capacities[pop]-1:0));
        assert(e.reads==int(owner!=0) && plot.iterations==int(check));
        for (int i=0;i<16;++i)
            assert(units[i].alive==!(transfer && i==owners[owner]*4));
        ++cases;
    }
    assert(cases==1344);
    // Only the two ordinary units owned by the original city owner can roll.
    {
        CvPlot plot; CvUnit units[11]; CvEventInfo e={0,100,0};
        for (int i=0;i<8;++i) plot.add(units[i],0,1<<i);
        plot.add(units[8],0,0); plot.add(units[9],1,0); plot.add(units[10],0,0);
        std::vector<IDInfo> ids; randomCalls=0;
        collectSummonDefectors(e,plot,0,ids);
        assert(randomCalls==2 && ids.size()==2 && ids[0].iID==8 && ids[1].iID==10);
    }
    for (int mode=BUMP;mode<=CALLBACK;++mode) {
        CvPlot plot; CvUnit original; CvPlayer p; p.mode=static_cast<TransferMode>(mode);
        CvEventInfo e={100,100,0}; bool catchup=true;
        CvCity old={0,2,NO_UNIT,&plot}; CvCity* city=&old;
        plot.add(original,0,0); original.xp=10; original.damage=22; original.level=3;
        acquireCityForSummonedPlayer(e,city,p,catchup);
        if (mode==LOST_CITY || mode==WRONG_OWNER) {
            assert(!city && p.total==0 && catchup && p.diffusion==0 && original.alive);
            continue;
        }
        assert(city==&plot.city && p.guards==1 && p.diffusion==1 && p.era==1 && !catchup);
        if (mode==BUMP) {
            assert(!original.alive && p.total==2 && p.created[0].xp==10);
            assert(p.created[0].level==3 && p.created[0].damage==22);
            CvPlot next; CvUnit second; next.add(second,0,0);
            CvCity old2={0,2,NO_UNIT,&next}; city=&old2;
            acquireCityForSummonedPlayer(e,city,p,catchup);
            assert(p.guards==2 && p.diffusion==1 && p.era==1 && !second.alive);
        }
        else if (mode==CALLBACK) assert(original.alive && !p.created[0].alive);
        else assert(p.total==1 && original.alive);
    }
    {
        CvPlot plot; CvPlayer p; CvUnit u; plot.add(u,0,0);
        std::vector<IDInfo> ids(1,u.id);
        CvEventInfo e={100,100,0}; p.fail=true;
        doWorldMilitaryUnitBreachforSummonedPlayer(e,plot,p,ids);
        assert(u.alive && p.total==0);
        p.fail=false; ids.clear(); plot.city.guard=NO_UNIT;
        doWorldMilitaryUnitBreachforSummonedPlayer(e,plot,p,ids);
        assert(p.total==0);
    }
    std::cout<<cases<<" military cases plus protection, displacement, acquisition, "
             <<"callback, missing conscript and allocation checks passed\n";
}
'''
with tempfile.TemporaryDirectory() as directory:
    tmp = Path(directory)
    cpp = tmp / 'check.cpp'
    cpp.write_text(stubs.replace('@WRAPPERS@', wrappers) + helpers + checks)
    subprocess.run(['g++', '-std=c++03', '-Wall', '-Wextra', '-Werror', '-pedantic',
                    '-fsanitize=address,undefined', '-no-pie', '-g', '-isystem', str(dll),
                    str(cpp), '-o', str(tmp / 'check')], check=True)
    subprocess.run([str(tmp / 'check')], check=True, env=dict(
        os.environ, ASAN_OPTIONS='detect_leaks=0', UBSAN_OPTIONS='halt_on_error=1'))
