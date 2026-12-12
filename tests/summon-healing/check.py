#!/usr/bin/env python3
"""Exercise live doEvents and Healing Plant effect code with deterministic engine stubs."""
import os
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[2]
source = (root / 'CvGameCoreDLL/CvPlayer.cpp').read_text()


def records(kind):
    tree = ET.parse(root / 'Assets/XML/Events' / ('CIV4' + kind + 's.xml'))
    for node in tree.iter():
        node.tag = node.tag.split('}')[-1]
    return {n.findtext('Type'): n for n in tree.iter(kind)}


def section(text, first, end):
    i = text.index(first)
    return text[i:text.index(end, i)]


trigger = records('EventTriggerInfo')['EVENTTRIGGER_HEALING_PLANT']
events = records('EventInfo')
choice = events['EVENT_HEALING_PLANT_3']
bonus = events['EVENT_HEALING_PLANT_6']
assert all(trigger.findtext(tag) == '0' for tag in (
    'bSinglePlayer', 'bPickCity', 'bPickPlayer', 'iMinPopulation', 'iNumUnits', 'iNumPlotsRequired'))
assert all(not len(trigger.find(tag)) for tag in ('OrPreReqs', 'AndPreReqs', 'PrereqEvents'))
assert not trigger.findtext('PythonCanDo') and choice.findtext('Type') in [
    e.text for e in trigger.findall('Events/Event')]
assert all(e.findtext('bPickCity') == e.findtext('bPickOtherPlayerCity') == '0'
           and not e.findtext('PythonCanDo') for e in (choice, bonus))
chances = {e.findtext('Event'): int(e.findtext('iEventChance'))
           for e in choice.findall('AdditionalEvents/EventChance')}
assert not len(choice.find('EventTimes'))
params = dict(WEIGHT=int(trigger.findtext('iWeight')), ANGER=int(choice.findtext('iHurryAnger')),
              HEALTH=int(bonus.findtext('iHealth')), LOSS=chances['EVENT_HEALING_PLANT_4'],
              GAIN=chances['EVENT_HEALING_PLANT_6'])
assert params == dict(WEIGHT=100, ANGER=2, HEALTH=2, LOSS=50, GAIN=90)

apply = section(source, 'void CvPlayer::applyEvent(', 'bool CvPlayer::isValidEventTech(')
effects = (section(apply, 'if (kEvent.getHealth() != 0)', 'FOR_EACH_NON_DEFAULT_PAIR') +
           section(apply, 'if (kEvent.getHurryAnger() != 0)', 'if (kEvent.getHappyTurns()') +
           section(apply, 'FOR_EACH_ENUM(Event)\n\t{\n\t\tif (kEvent.getAdditionalEventTime',
                   'else\n\t\t{\n\t\t\tbool bSetTimer') + '}')
do_events = section(source, 'void CvPlayer::doEvents()', '\n}\n') + '\n}\n'
cpp = r"""
#include <cassert>
#include <iostream>
#include <utility>
#include <vector>
enum { GAMEOPTION_NO_EVENTS, limitEventTrigger=1, limitEvent=7 };
#define FOR_EACH_ENUM(T) for(int eLoop##T=0;eLoop##T<limit##T;++eLoop##T)
#define FOR_EACH_CITY_VAR(p,owner) for(City* p=city;p!=NULL;p=NULL)
struct CvGameSpeedInfo { enum { EventRollSidesPercent }; };
struct Globals {
    int turn;
    Globals& getGame(){return *this;}
    Globals& getInfo(int){return *this;}
    bool isOption(int){return false;}
    int getGameSpeedType(){return 0;}
    int get(int){return 100;}
    int getGameTurn(){return turn;}
    int getElapsedGameTurns(){return turn;}
    int getDefineINT(const char*){return 10;}
    int getEventChancePerTurn(){return 1;}
} GC;
struct City {
    int anger;
    int flatHurryAngerLength(){return 3;}
    void changeHurryAngerTimer(int n){anger+=n;}
};
struct Event {
    int id;
    int getHealth(){return id==6?HEALTH:0;}
    int getHurryAnger(){return id==3?ANGER:0;}
    int getAdditionalEventTime(int){return 0;}
    int getAdditionalEventChance(int e){return id==3?(e==4?LOSS:e==6?GAIN:0):0;}
};
struct EventTriggeredData { int m_iTurn,m_iId; int getID()const{return m_iId;} } data;
typedef std::vector<std::pair<int,EventTriggeredData> > CvEventMap;
struct CvPlayer {
    bool pending, due;
    City* city;
    int weight, gainRoll, queries, draws, fired, health, expired;
    CvEventMap m_mapEventsOccured;
    bool isInitializingSummon()const{return pending;}
    bool isMinorCiv()const{return false;}
    bool isBarbarian()const{return false;}
    int getCurrentEra()const{return 0;}
    bool checkExpireEvent(int, EventTriggeredData&){return true;}
    void expireEvent(int, EventTriggeredData&, bool){++expired;}
    EventTriggeredData* getEventCountdown(int id){return due && id==6?&data:NULL;}
    void resetEventCountdown(int){due=false;}
    void deleteEventTriggered(int){}
    int getEventTriggerWeight(int){++queries;return weight;}
    EventTriggeredData* initTriggeredData(int){return &data;}
    void trigger(int){trigger(data);}
    void trigger(EventTriggeredData&){++fired;applyEvent(3,0);} // Force AI choice 3.
    bool canDoEvent(int, EventTriggeredData&){return true;}
    int SyncRandNum(int bound){
        // Pass both weighted draws, avoid the population loss, then test the health cutoff.
        int i=draws++ - (weight>0?2:0);
        int roll=i<0?0:i==0?99:gainRoll;
        assert(roll<bound);return roll;
    }
    void changeExtraHealth(int n){health+=n;}
    void applyEvent(int id,int iEventTriggeredId,bool=true){
        assert(id==3 || id==6);
        Event kEvent={id};
        EventTriggeredData* pTriggeredData=&data;
""" + effects + r"""
    }
    void doEvents();
};
""" + do_events + r"""
int main(){
    for(int mode=0;mode<3;++mode) for(int owns=0;owns<2;++owns) for(int roll=89;roll<=90;++roll){
        // Force -1 during the initial delay, then check a due countdown separately.
        GC.turn=mode==0?20:1;
        City c={0};
        CvPlayer p=CvPlayer();
        p.pending=true;p.city=owns?&c:NULL;p.gainRoll=roll;
        p.weight=mode==0?WEIGHT:mode==1?-1:0;
        p.due=mode==2;
        p.m_mapEventsOccured.push_back(std::make_pair(1,data));
        p.doEvents();
        assert(!p.expired && p.m_mapEventsOccured.size()==1);
        assert(!p.queries && !p.draws && !p.fired && !p.health && !c.anger && p.due==(mode==2));
        // Unprotected zero-city state models the previous bug. A city pays the anger cost.
        p.pending=false;
        p.doEvents();
        assert(p.expired==1 && p.m_mapEventsOccured.empty());
        assert(p.queries==1 && p.fired==(mode!=2) && !p.due);
        assert(p.draws==(mode==0?4:mode==1?2:0));
        assert(p.health==((mode==2 || roll<GAIN)?HEALTH:0));
        assert(c.anger==((owns && mode!=2)?ANGER*c.flatHurryAngerLength():0));
    }
    std::cout<<"Healing Plant: pending slots skipped weighted, forced, expiry and countdown processing. Controls passed.\n";
}
"""
with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'check.cpp'
    path.write_text(cpp)
    exe = str(path.with_suffix(''))
    subprocess.run(['g++', '-std=c++03', '-Wall', '-Wextra', '-Werror', '-pedantic', '-no-pie',
                    '-fsanitize=address,undefined', *['-D%s=%d' % item for item in params.items()],
                    str(path), '-o', exe], check=True)
    subprocess.run([exe], check=True, env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0',
                                               UBSAN_OPTIONS='halt_on_error=1'))
