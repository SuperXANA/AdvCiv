#!/usr/bin/env python3
"""Compile the actual equipment trade rule functions against small stubs and
check their behaviour.

Covers the armory, AI willingness and proposal selection functions plus the
validation prefix of CvDeal::addTradeItems, using the real trade lists.
Extracts the leader threshold accessor alongside the AI rules. XML loading,
final counterproposal terms and deal effects are outside this fixture.
"""
import argparse
from pathlib import Path
import os
import subprocess
import tempfile

args = argparse.ArgumentParser(description=__doc__)
args.add_argument('--source-root', type=Path, default=Path(__file__).resolve().parents[2])
args.add_argument('--case', choices=('rules', 'armory', 'deal', 'personality'))
options = args.parse_args()
source_root = options.source_root / 'CvGameCoreDLL'

def method(source, signature):
    start = source.index(signature)
    brace, depth = source.index('{', start), 1
    end = brace + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]

player = (source_root / 'CvPlayer.cpp').read_text(encoding='latin-1')
header = (source_root / 'CvPlayer.h').read_text(encoding='latin-1')
ai = (source_root / 'CvPlayerAI.cpp').read_text(encoding='latin-1')
deal = (source_root / 'CvDeal.cpp').read_text(encoding='latin-1')
leader = (source_root / 'CvInfo_Civilization.cpp').read_text(encoding='latin-1')
leader_header = (source_root / 'CvInfo_Civilization.h').read_text(encoding='latin-1')
has_personality = 'AI_equipmentReceiveTrade(' in ai
if options.case == 'personality' and not has_personality:
    args.error('this source revision has no equipment personality methods')
methods = '\n'.join(
    [method(player, s) for s in [
        'void CvPlayer::changeEquipmentCount(EquipmentTypes',
        'void CvPlayer::changeEquipmentInUseCount(EquipmentTypes',
        'bool CvPlayer::canTradeEquipmentTo(PlayerTypes',
        'bool CvPlayer::giveEquipmentTo(PlayerTypes']] +
    [method(ai, s) for s in [
        'int CvPlayerAI::AI_equipmentTradeVal(EquipmentTypes',
        'DenialTypes CvPlayerAI::AI_equipmentTrade(EquipmentTypes']])
if has_personality:
    methods += '\n' + '\n'.join([method(ai, s) for s in [
        'DenialTypes CvPlayerAI::AI_equipmentReceiveTrade(EquipmentTypes',
        'int CvPlayerAI::AI_equipmentTradePriority(EquipmentTypes',
        'bool CvPlayerAI::AI_checkEquipmentTradeAttitude(PlayerTypes',
        'bool CvPlayerAI::AI_proposeEquipmentTrade(PlayerTypes']] +
    [method(leader, 'AttitudeTypes CvLeaderHeadInfo::getEquipmentRefuseAttitudeThreshold(')])

preflight = 'bool canAccommodateEquipmentTrades('
# Optional for negative controls against versions before this helper existed.
if preflight in deal:
    methods += '\nnamespace {\n' + method(deal, preflight) + '\n}\n'
add_deal = deal.index('void CvDeal::addTradeItems(')
after_validation = deal.index('\n\t// <advc.130p>\n\tTeamTypes eWarTradeTarget', add_deal)
methods += '\n' + deal[add_deal:after_validation] + '\n    ++accepted;\n}\n'

stub = r'''
#include <cassert>
#include <algorithm>
#include <climits>
#include <cstring>
enum EquipmentTypes { NO_EQUIPMENT = -1, EQ_A, EQ_B, EQ_C, NUM_EQ };
enum PlayerTypes { NO_PLAYER = -1, P0, P1, P2, NUM_P, MAX_PLAYERS = NUM_P };
enum TeamTypes { NO_TEAM = -1, T0, T1, T2 };
enum AttitudeTypes { NO_ATTITUDE = -1, ATT_FURIOUS, ATT_ANNOYED, ATT_CAUTIOUS, ATT_PLEASED, ATT_FRIENDLY };
enum DenialTypes { NO_DENIAL = -1, DENIAL_UNKNOWN, DENIAL_ATTITUDE, DENIAL_NO_GAIN, DENIAL_WORST_ENEMY };
#define FAssert(x) ((void)0)
#define FAssertMsg(x, message) ((void)0)
#define MAX_SHORT SHRT_MAX
#define MAX_INT INT_MAX
#define FOR_EACH_ENUM(Equipment) \
    for (EquipmentTypes eLoopEquipment = EQ_A; eLoopEquipment < NUM_EQ; \
         eLoopEquipment = (EquipmentTypes)(eLoopEquipment + 1))
int g_errors = 0;
#define FErrorMsg(x) (++g_errors)
#define SAFE_DELETE(p) do { delete (p); (p) = NULL; } while (false)
#define CONCATVARNAME_IMPL(prefix, suffix) prefix##suffix
#define CONCATVARNAME(prefix, suffix) CONCATVARNAME_IMPL(prefix, suffix)
namespace boost {
    class noncopyable {
    protected:
        noncopyable() {}
    private:
        noncopyable(noncopyable const&);
        noncopyable& operator=(noncopyable const&);
    };
}
typedef unsigned char byte;
struct FDataStreamBase {
    void Read(int*);
    void Read(size_t, byte*);
    void Write(int);
    void Write(size_t, byte const*);
};
#include "LinkedList.h"
enum TradeableItems { TRADE_GOLD, TRADE_EQUIPMENT, TRADE_VASSAL };
struct TradeData {
    TradeableItems m_eItemType;
    int m_iData;
    TradeData(TradeableItems e, int i) : m_eItemType(e), m_iData(i) {}
};
// The native macro relies on MSVC accepting a comma expression ending in NULL.
// Keep its advance-before-body behavior, with an explicit pointer for GCC.
#undef FOR_EACH_TRADE_ITEM_VAR2
#undef FOR_EACH_TRADE_ITEM
#define FOR_EACH_TRADE_ITEM_VAR2(item, list) \
    CLLNode<TradeData>* pANON_LINKLIST_NODE = (list).head(); \
    for (TradeData* item = NULL; \
         pANON_LINKLIST_NODE != NULL && \
         ((item = &pANON_LINKLIST_NODE->m_data), true) && \
         (pANON_LINKLIST_NODE = CLinkList<TradeData>::static_next(pANON_LINKLIST_NODE), true); )
#define FOR_EACH_TRADE_ITEM(list) \
    for (CLLNode<TradeData> const* pNode = (list).head(); pNode != NULL; \
         pNode = CLinkList<TradeData>::static_next(pNode)) \
        for (TradeData const* pItem = &pNode->m_data; pItem != NULL; pItem = NULL)
struct CvEquipmentInfo {
    bool trade, personal; int value;
    CvEquipmentInfo() : trade(true), personal(false), value(100) {}
    bool isTrade() const { return trade; }
    bool isPersonalWeapon() const { return personal; }
    int getAITradeValue() const { return value; }
};
struct CvLeaderHeadInfo {
    AttitudeTypes strategic;
    @EQUIPMENT_LEADER_FIELDS@
    CvLeaderHeadInfo() : strategic(ATT_ANNOYED),
        @EQUIPMENT_LEADER_INITIALIZERS@ {}
    AttitudeTypes getStrategicBonusRefuseAttitudeThreshold() const { return strategic; }
    AttitudeTypes getEquipmentRefuseAttitudeThreshold(int, AttitudeTypes) const;
    @EQUIPMENT_RESERVE_GETTER@
    @EQUIPMENT_SUPPLY_GETTER@
};
struct Globals {
    CvEquipmentInfo eq[NUM_EQ]; CvLeaderHeadInfo leaders[NUM_P];
    int getNumEquipmentInfos() const { return NUM_EQ; }
    CvEquipmentInfo const& getInfo(EquipmentTypes e) const { assert(e >= 0 && e < NUM_EQ); return eq[e]; }
    CvLeaderHeadInfo const& getInfo(int p) const { return leaders[p]; }
} GC;
struct Map { short v[NUM_EQ]; Map() { for (int i = 0; i < NUM_EQ; ++i) v[i] = 0; }
    int get(EquipmentTypes e) const { assert(e >= 0 && e < NUM_EQ); return v[e]; }
    void set(EquipmentTypes e, int c) { assert(e >= 0 && e < NUM_EQ); v[e] = (short)c; }
    void add(EquipmentTypes e, int c) { set(e, get(e) + (short)c); }
};
struct CvTeamAI {
    TeamTypes id, worst; bool vassalOf[3], war[3];
    CvTeamAI() : id(NO_TEAM), worst(NO_TEAM) { for (int i = 0; i < 3; ++i) vassalOf[i] = war[i] = false; }
    bool isVassal(TeamTypes t) const { return vassalOf[t]; }
    bool isAtWar(TeamTypes t) const { return war[t]; }
    TeamTypes AI_getWorstEnemy() const { return worst; }
    int AI_roundTradeVal(int v) const { return v; }
};
CvTeamAI g_teams[3];
struct CvPlayer {
    PlayerTypes id; TeamTypes team; bool human; AttitudeTypes att[NUM_P];
    Map m_aiEquipmentCount, m_aiEquipmentInUseCount;
    CvPlayer() : id(NO_PLAYER), team(NO_TEAM), human(false) { for (int i = 0; i < NUM_P; ++i) att[i] = ATT_PLEASED; }
    PlayerTypes getID() const { return id; }
    TeamTypes getTeam() const { return team; }
    bool isHuman() const { return human; }
    int getPersonalityType() const { return id; }
    AttitudeTypes AI_getAttitude(PlayerTypes p) const { return att[p]; }
    int AI_goldTradeValuePercent() const { return 200; }
    int getEquipmentCount(EquipmentTypes e) const { return m_aiEquipmentCount.get(e); }
    int getEquipmentInUseCount(EquipmentTypes e) const { return m_aiEquipmentInUseCount.get(e); }
    @TRADEABLE_EQUIPMENT@
    void changeEquipmentCount(EquipmentTypes, int);
    void changeEquipmentInUseCount(EquipmentTypes, int);
    bool canTradeEquipmentTo(PlayerTypes, EquipmentTypes) const;
    bool giveEquipmentTo(PlayerTypes, EquipmentTypes);
    int AI_equipmentTradeVal(EquipmentTypes) const;
    DenialTypes AI_equipmentTrade(EquipmentTypes, PlayerTypes) const;
    DenialTypes AI_equipmentReceiveTrade(EquipmentTypes, PlayerTypes) const;
    int AI_equipmentTradePriority(EquipmentTypes, PlayerTypes) const;
    bool AI_checkEquipmentTradeAttitude(PlayerTypes, CLinkList<TradeData> const&) const;
    bool AI_proposeEquipmentTrade(PlayerTypes, CLinkList<TradeData>&, CLinkList<TradeData>&) const;
    bool AI_counterPropose(PlayerTypes, CLinkList<TradeData>&, CLinkList<TradeData>&, bool, bool) const
    { return true; }
    bool canTradeItem(PlayerTypes eTo, TradeData const& item, bool denial = false) const {
        if (item.m_eItemType == TRADE_EQUIPMENT)
            return canTradeEquipmentTo(eTo, (EquipmentTypes)item.m_iData) &&
                (!denial || AI_equipmentTrade((EquipmentTypes)item.m_iData, eTo) == NO_DENIAL);
        return item.m_iData >= 0;
    }
};
typedef CvPlayer CvPlayerAI;
CvPlayer g_players[NUM_P];
CvPlayer& GET_PLAYER(PlayerTypes p) { assert(p >= 0 && p < NUM_P); return g_players[p]; }
CvTeamAI& GET_TEAM(TeamTypes t) { return g_teams[t]; }
TeamTypes TEAMID(PlayerTypes p) { return g_players[p].team; }
struct CvDeal {
    int accepted;
    CvDeal() : accepted(0) {}
    PlayerTypes getFirstPlayer() const { return P0; }
    PlayerTypes getSecondPlayer() const { return P1; }
    bool isVassalTrade(CLinkList<TradeData> const& list) const {
        return list.head() != NULL && list.head()->m_data.m_eItemType == TRADE_VASSAL;
    }
    void addTradeItems(CLinkList<TradeData>&, CLinkList<TradeData>&, bool);
};
'''
stub = stub.replace('@TRADEABLE_EQUIPMENT@', method(header, 'int getNumTradeableEquipment(EquipmentTypes'))
if has_personality:
    field_start = leader_header.index('enum { INHERIT_EQUIPMENT_TRADE_THRESHOLD')
    field_end = leader_header.index('// <advc.xmldefault>', field_start)
    init_start = leader.index('m_iEquipmentRefuseAttitudeThreshold(INHERIT_EQUIPMENT_TRADE_THRESHOLD)')
    init_end = leader.index('{}', init_start)
    stub = '#define TEST_EQUIPMENT_PERSONALITY\n' + stub
    stub = stub.replace('@EQUIPMENT_LEADER_FIELDS@', leader_header[field_start:field_end])
    stub = stub.replace(',\n        @EQUIPMENT_LEADER_INITIALIZERS@', ',\n' + leader[init_start:init_end])
    stub = stub.replace('@EQUIPMENT_RESERVE_GETTER@', method(leader_header, 'int getEquipmentTradeReserve()'))
    stub = stub.replace('@EQUIPMENT_SUPPLY_GETTER@', method(leader_header, 'int getEquipmentTradeSupplyPreference()'))
else:
    stub = stub.replace(',\n        @EQUIPMENT_LEADER_INITIALIZERS@', '')
    for marker in ('@EQUIPMENT_LEADER_FIELDS@', '@EQUIPMENT_RESERVE_GETTER@', '@EQUIPMENT_SUPPLY_GETTER@'):
        stub = stub.replace(marker, '')

checks = r'''
void reset() {
    GC = Globals(); g_errors = 0;
    for (int i = 0; i < NUM_P; ++i) { g_players[i] = CvPlayer(); g_players[i].id = (PlayerTypes)i; g_players[i].team = (TeamTypes)i; }
    for (int i = 0; i < 3; ++i) { g_teams[i] = CvTeamAI(); g_teams[i].id = (TeamTypes)i; }
}
void checkRules() {
    reset(); CvPlayer& a = g_players[P0]; CvPlayer& b = g_players[P1];
    // Nothing owned: nothing to trade.
    assert(!a.canTradeEquipmentTo(P1, EQ_A) && !a.giveEquipmentTo(P1, EQ_A));
    a.changeEquipmentCount(EQ_A, 1);
    assert(a.canTradeEquipmentTo(P1, EQ_A));
    // Invalid ids and targets are rejected without touching the info array.
    assert(!a.canTradeEquipmentTo(P1, NO_EQUIPMENT) && !a.canTradeEquipmentTo(P1, (EquipmentTypes)NUM_EQ));
    assert(!a.canTradeEquipmentTo(P0, EQ_A) && !a.canTradeEquipmentTo(NO_PLAYER, EQ_A));
    a.changeEquipmentCount((EquipmentTypes)NUM_EQ, 1); a.changeEquipmentInUseCount(NO_EQUIPMENT, 1);
    assert(g_errors == 2);
    // bTrade flag and personal pieces.
    GC.eq[EQ_A].trade = false; assert(!a.canTradeEquipmentTo(P1, EQ_A)); GC.eq[EQ_A].trade = true;
    GC.eq[EQ_A].personal = true; assert(!a.canTradeEquipmentTo(P1, EQ_A)); GC.eq[EQ_A].personal = false;
    // A piece carried by a unit can't be traded; a second, spare one can.
    a.changeEquipmentInUseCount(EQ_A, 1);
    assert(a.getNumTradeableEquipment(EQ_A) == 0 && !a.canTradeEquipmentTo(P1, EQ_A));
    a.changeEquipmentCount(EQ_A, 1); assert(a.canTradeEquipmentTo(P1, EQ_A));
    // No duplicates for the receiver.
    b.changeEquipmentCount(EQ_A, 1); assert(!a.canTradeEquipmentTo(P1, EQ_A) && !a.giveEquipmentTo(P1, EQ_A));
    assert(a.getEquipmentCount(EQ_A) == 2 && b.getEquipmentCount(EQ_A) == 1);
    b.changeEquipmentCount(EQ_A, -1);
    // The hand-over moves exactly one piece and can't be repeated.
    assert(a.giveEquipmentTo(P1, EQ_A));
    assert(a.getEquipmentCount(EQ_A) == 1 && b.getEquipmentCount(EQ_A) == 1 && a.getEquipmentInUseCount(EQ_A) == 1);
    assert(!a.giveEquipmentTo(P1, EQ_A) && a.getEquipmentCount(EQ_A) == 1);
    // The receiver can't hand it back while the giver still owns one.
    assert(!b.canTradeEquipmentTo(P0, EQ_A));
    // Other types are unaffected.
    assert(a.getEquipmentCount(EQ_B) == 0 && b.getEquipmentCount(EQ_C) == 0);

    // Valuation: gold price times the gold conversion; 0 if unpriced or invalid.
    reset();
    assert(g_players[P0].AI_equipmentTradeVal(EQ_A) == 200 && g_players[P2].AI_equipmentTradeVal(EQ_A) == 200);
    GC.eq[EQ_B].value = 0; assert(g_players[P0].AI_equipmentTradeVal(EQ_B) == 0);
    GC.eq[EQ_B].value = -5; assert(g_players[P0].AI_equipmentTradeVal(EQ_B) == 0);
    assert(g_players[P0].AI_equipmentTradeVal(NO_EQUIPMENT) == 0 && g_players[P0].AI_equipmentTradeVal((EquipmentTypes)NUM_EQ) == 0);

    // Denial.
    reset(); CvPlayer& ai = g_players[P0]; g_players[P1].human = true;
    ai.changeEquipmentCount(EQ_A, 1);
    assert(ai.AI_equipmentTrade(EQ_A, P1) == NO_DENIAL);          // human may ask for the last piece
    assert(ai.AI_equipmentTrade(EQ_A, P2) == DENIAL_NO_GAIN);     // another AI may not
    ai.changeEquipmentCount(EQ_A, 1);
    assert(ai.AI_equipmentTrade(EQ_A, P2) == NO_DENIAL);          // spare piece
    GC.eq[EQ_A].value = 0; assert(ai.AI_equipmentTrade(EQ_A, P1) == DENIAL_UNKNOWN); GC.eq[EQ_A].value = 100;
    assert(ai.AI_equipmentTrade(NO_EQUIPMENT, P1) == DENIAL_UNKNOWN);
    ai.att[P1] = ATT_ANNOYED; assert(ai.AI_equipmentTrade(EQ_A, P1) == DENIAL_ATTITUDE);
    ai.att[P1] = ATT_CAUTIOUS; assert(ai.AI_equipmentTrade(EQ_A, P1) == NO_DENIAL);
    g_teams[T0].worst = T1; assert(ai.AI_equipmentTrade(EQ_A, P1) == DENIAL_WORST_ENEMY);
    g_teams[T0].war[T1] = true; assert(ai.AI_equipmentTrade(EQ_A, P1) == NO_DENIAL);   // peace deals
    g_teams[T0].war[T1] = false; g_teams[T0].vassalOf[T1] = true; assert(ai.AI_equipmentTrade(EQ_A, P1) == NO_DENIAL);
    ai.human = true; GC.eq[EQ_A].value = 0; assert(ai.AI_equipmentTrade(EQ_A, P2) == NO_DENIAL); // humans decide for themselves
}

void checkArmory() {
    reset(); CvPlayer& a = g_players[P0]; CvPlayer& b = g_players[P1];
    a.changeEquipmentCount(EQ_A, 1);
    a.changeEquipmentInUseCount(EQ_A, 1);
    a.changeEquipmentInUseCount(EQ_A, -2);
    assert(a.getEquipmentInUseCount(EQ_A) == 1 && !a.canTradeEquipmentTo(P1, EQ_A));
    a.changeEquipmentCount(EQ_A, -1);
    assert(a.getEquipmentCount(EQ_A) == 1);
    a.changeEquipmentInUseCount(EQ_A, 1);
    assert(a.getEquipmentInUseCount(EQ_A) == 1);
    a.changeEquipmentInUseCount(EQ_A, INT_MIN);
    a.changeEquipmentInUseCount(EQ_A, INT_MAX);
    assert(a.getEquipmentInUseCount(EQ_A) == 1);
    a.changeEquipmentCount(EQ_A, INT_MIN);
    a.changeEquipmentCount(EQ_A, INT_MAX);
    assert(a.getEquipmentCount(EQ_A) == 1);

    a.changeEquipmentCount(EQ_B, SHRT_MAX);
    a.changeEquipmentCount(EQ_B, 1);
    assert(a.getEquipmentCount(EQ_B) == SHRT_MAX);
    a.changeEquipmentInUseCount(EQ_B, SHRT_MAX);
    a.changeEquipmentInUseCount(EQ_B, 1);
    assert(a.getEquipmentInUseCount(EQ_B) == SHRT_MAX);
    a.changeEquipmentInUseCount(EQ_B, -SHRT_MAX);
    assert(a.getEquipmentInUseCount(EQ_B) == 0);
    a.changeEquipmentCount(EQ_B, -SHRT_MAX);
    assert(a.getEquipmentCount(EQ_B) == 0);

    // Model malformed old storage without changing the serialized format.
    a.m_aiEquipmentInUseCount.set(EQ_A, -1);
    assert(a.getNumTradeableEquipment(EQ_A) == 0 && !a.giveEquipmentTo(P1, EQ_A));
    a.changeEquipmentInUseCount(EQ_A, 1);
    assert(a.getNumTradeableEquipment(EQ_A) == 1);
    b.m_aiEquipmentInUseCount.set(EQ_A, 2);
    assert(!a.giveEquipmentTo(P1, EQ_A) && a.getEquipmentCount(EQ_A) == 1);
    b.m_aiEquipmentInUseCount.set(EQ_A, 0);
    b.m_aiEquipmentCount.set(EQ_A, -1);
    assert(!a.giveEquipmentTo(P1, EQ_A) && a.getEquipmentCount(EQ_A) == 1);
    assert(!a.giveEquipmentTo(MAX_PLAYERS, EQ_A));
    b.changeEquipmentCount(EQ_A, 1);
    assert(a.giveEquipmentTo(P1, EQ_A) && b.getEquipmentCount(EQ_A) == 1);
}

void checkDeal() {
    reset(); CvPlayer& a = g_players[P0]; CvPlayer& b = g_players[P1];
    a.changeEquipmentCount(EQ_A, 2);
    b.changeEquipmentCount(EQ_B, 2);
    a.changeEquipmentCount(EQ_C, 1);
    CLinkList<TradeData> first, second;
    CvDeal deal;
    first.insertAtEnd(TradeData(TRADE_EQUIPMENT, EQ_A));
    first.insertAtEnd(TradeData(TRADE_GOLD, 1));
    first.insertAtEnd(TradeData(TRADE_EQUIPMENT, EQ_A));
    second.insertAtEnd(TradeData(TRADE_GOLD, 5));
    deal.addTradeItems(first, second, true);
    assert(deal.accepted == 0);
    deal.addTradeItems(first, second, false);
    assert(deal.accepted == 0);
    first.clear();
    first.insertAtEnd(TradeData(TRADE_EQUIPMENT, EQ_A));
    second.insertAtEnd(TradeData(TRADE_EQUIPMENT, EQ_B));
    second.insertAtEnd(TradeData(TRADE_EQUIPMENT, EQ_B));
    deal.addTradeItems(first, second, true);
    assert(deal.accepted == 0);
    second.clear();
    second.insertAtEnd(TradeData(TRADE_EQUIPMENT, EQ_B));
    first.insertAtEnd(TradeData(TRADE_EQUIPMENT, EQ_C));
    deal.addTradeItems(first, second, true);
    assert(deal.accepted == 1);

    // Force bypasses ordinary validation but not equipment that couldn't transfer.
    second.insertAtEnd(TradeData(TRADE_EQUIPMENT, NO_EQUIPMENT));
    deal.addTradeItems(first, second, false);
    assert(deal.accepted == 1);
    first.clear(); second.clear();
    second.insertAtEnd(TradeData(TRADE_GOLD, -1));
    deal.addTradeItems(first, second, true);
    assert(deal.accepted == 1);
    deal.addTradeItems(first, second, false);
    assert(deal.accepted == 2);
}

#ifdef TEST_EQUIPMENT_PERSONALITY
void checkPersonality() {
    reset(); CvPlayer& seller = g_players[P0]; CvPlayer& buyer = g_players[P1];
    CvLeaderHeadInfo& sellLeader = GC.leaders[P0];
    CvLeaderHeadInfo& buyLeader = GC.leaders[P1];
    CLinkList<TradeData> weGive, theyGive;
    TradeData a(TRADE_EQUIPMENT, EQ_A);
    TradeData b(TRADE_EQUIPMENT, EQ_B);
    seller.changeEquipmentCount(EQ_A, 1);
    seller.changeEquipmentCount(EQ_B, 2);
    seller.changeEquipmentInUseCount(EQ_B, 1);
    theyGive.insertAtEnd(TradeData(TRADE_GOLD, 1));
    assert(buyer.AI_checkEquipmentTradeAttitude(P0, theyGive)); // only equipment gets a new gate
    theyGive.insertAtEnd(a);
    assert(buyer.AI_checkEquipmentTradeAttitude(P0, theyGive)); // default buyer has no gate

    // Seller defaults exactly to the old threshold. A human may ask for a last idle piece.
    buyer.human = true;
    seller.att[P1] = ATT_CAUTIOUS;
    assert(seller.AI_equipmentTrade(EQ_A, P1) == NO_DENIAL);
    assert(seller.AI_equipmentTrade(EQ_B, P1) == NO_DENIAL);
    sellLeader.m_iEquipmentRefuseAttitudeThreshold = ATT_CAUTIOUS;
    assert(seller.AI_equipmentTrade(EQ_A, P1) == DENIAL_ATTITUDE); // equality refuses
    assert(seller.AI_equipmentTrade(EQ_B, P1) == DENIAL_ATTITUDE); // absent bucket inherits main
    sellLeader.m_iEquipmentSingleCopyRefuseAttitudeThreshold = ATT_FRIENDLY;
    sellLeader.m_iEquipmentMultipleCopiesRefuseAttitudeThreshold = NO_ATTITUDE; // explicit NO_ATTITUDE overrides the main threshold
    assert(seller.AI_equipmentTrade(EQ_A, P1) == DENIAL_ATTITUDE);
    assert(seller.AI_equipmentTrade(EQ_B, P1) == NO_DENIAL); // one in use still counts toward multi
    sellLeader.m_iEquipmentTradeReserve = 1;
    assert(seller.AI_equipmentTrade(EQ_B, P1) == DENIAL_NO_GAIN); // reserve counts idle pieces
    seller.changeEquipmentCount(EQ_B, 1);
    assert(seller.AI_equipmentTrade(EQ_B, P1) == NO_DENIAL);
    sellLeader.m_iEquipmentTradeReserve = 2;
    assert(seller.AI_equipmentTrade(EQ_B, P1) == DENIAL_NO_GAIN);
    g_teams[T0].worst = T1;
    assert(seller.AI_equipmentTrade(EQ_B, P1) == DENIAL_WORST_ENEMY);
    g_teams[T0].war[T1] = true;
    assert(seller.AI_equipmentTrade(EQ_B, P1) == NO_DENIAL); // unchanged peace-deal exception
    g_teams[T0].war[T1] = false;
    sellLeader.m_iEquipmentTradeReserve = 0;
    g_teams[T0].worst = NO_TEAM;
    assert(seller.AI_equipmentTrade(EQ_B, P1) == NO_DENIAL);

    // Receiving AI uses its threshold and attitude, not the human seller's.
    seller.human = true;
    buyer.human = false;
    buyLeader.m_iEquipmentRefuseAttitudeThreshold = ATT_CAUTIOUS;
    buyer.att[P0] = ATT_CAUTIOUS;
    assert(!buyer.AI_checkEquipmentTradeAttitude(P0, theyGive));
    assert(buyer.AI_equipmentReceiveTrade(EQ_A, P0) == DENIAL_ATTITUDE);
    buyLeader.m_iEquipmentSingleCopyRefuseAttitudeThreshold = NO_ATTITUDE;
    assert(buyer.AI_checkEquipmentTradeAttitude(P0, theyGive));
    theyGive.insertAtEnd(b);
    assert(!buyer.AI_checkEquipmentTradeAttitude(P0, theyGive)); // one rejected item rejects the list
    buyLeader.m_iEquipmentMultipleCopiesRefuseAttitudeThreshold = ATT_ANNOYED;
    assert(buyer.AI_checkEquipmentTradeAttitude(P0, theyGive));
    buyLeader.m_iEquipmentMultipleCopiesRefuseAttitudeThreshold = ATT_FRIENDLY; // even Friendly is refused
    buyer.att[P0] = ATT_FRIENDLY;
    assert(!buyer.AI_checkEquipmentTradeAttitude(P0, theyGive));
    g_teams[T1].war[T0] = true;
    assert(buyer.AI_checkEquipmentTradeAttitude(P0, theyGive));
    g_teams[T1].war[T0] = false;
    g_teams[T1].vassalOf[T0] = true;
    assert(buyer.AI_checkEquipmentTradeAttitude(P0, theyGive));
    g_teams[T1].vassalOf[T0] = false;
    buyer.team = T0;
    assert(buyer.AI_checkEquipmentTradeAttitude(P0, theyGive));
    buyer.team = T1;
    buyer.human = true;
    assert(buyer.AI_checkEquipmentTradeAttitude(P0, theyGive)); // humans decide for themselves
    buyer.human = false;

    // Unchanged pricing; adjusted private rank tilts a deterministic tie in AI proposals.
    assert(seller.AI_equipmentTradeVal(EQ_A) == 200 && seller.AI_equipmentTradeVal(EQ_B) == 200);
    assert(buyer.AI_equipmentTradeVal(EQ_A) == 200 && buyer.AI_equipmentTradeVal(EQ_B) == 200);
    assert(buyer.AI_equipmentTradePriority(EQ_A, P0) == 200);
    assert(buyer.AI_equipmentTradePriority(EQ_B, P0) == 200);
    buyLeader.m_iEquipmentMultipleCopiesRefuseAttitudeThreshold = NO_ATTITUDE;
    assert(buyer.AI_proposeEquipmentTrade(P0, weGive, theyGive));
    assert(weGive.getLength() == 0 && theyGive.getLength() == 1 && theyGive.head()->m_data.m_iData == EQ_A);
    buyLeader.m_iEquipmentTradeSupplyPreference = 40;
    assert(buyer.AI_equipmentTradePriority(EQ_A, P0) == 200);
    assert(buyer.AI_equipmentTradePriority(EQ_B, P0) == 280);
    assert(buyer.AI_equipmentTradeVal(EQ_B) == 200);
    assert(buyer.AI_proposeEquipmentTrade(P0, weGive, theyGive));
    assert(weGive.getLength() == 0 && theyGive.getLength() == 1 && theyGive.head()->m_data.m_iData == EQ_B);
    seller.changeEquipmentInUseCount(EQ_B, -1);
    assert(buyer.AI_equipmentTradePriority(EQ_B, P0) == 240);
    buyLeader.m_iEquipmentTradeSupplyPreference = -40;
    assert(buyer.AI_equipmentTradePriority(EQ_A, P0) == 200);
    assert(buyer.AI_equipmentTradePriority(EQ_B, P0) == 160);
    assert(buyer.AI_proposeEquipmentTrade(P0, weGive, theyGive));
    assert(weGive.getLength() == 0 && theyGive.getLength() == 1 && theyGive.head()->m_data.m_iData == EQ_A);
    buyLeader.m_iEquipmentTradeSupplyPreference = -100;
    seller.changeEquipmentInUseCount(EQ_B, 1);
    assert(buyer.AI_equipmentTradePriority(EQ_B, P0) == 1);
    GC.eq[EQ_B].value = 0;
    buyLeader.m_iEquipmentTradeSupplyPreference = 100;
    assert(buyer.AI_equipmentTradePriority(EQ_B, P0) == 0); // supply cannot price an unpriced item
    GC.eq[EQ_B].value = 100;

    // Proposals respect both buy-side attitude and hard transfer restrictions.
    buyLeader.m_iEquipmentMultipleCopiesRefuseAttitudeThreshold = ATT_FRIENDLY;
    assert(buyer.AI_proposeEquipmentTrade(P0, weGive, theyGive));
    assert(theyGive.head()->m_data.m_iData == EQ_A);
    buyLeader.m_iEquipmentSingleCopyRefuseAttitudeThreshold = ATT_FRIENDLY;
    assert(!buyer.AI_proposeEquipmentTrade(P0, weGive, theyGive));
    buyLeader.m_iEquipmentSingleCopyRefuseAttitudeThreshold = buyLeader.m_iEquipmentMultipleCopiesRefuseAttitudeThreshold = NO_ATTITUDE;
    buyer.changeEquipmentCount(EQ_B, 1);
    assert(!seller.canTradeItem(P1, b));
    assert(buyer.AI_proposeEquipmentTrade(P0, weGive, theyGive));
    assert(theyGive.head()->m_data.m_iData == EQ_A);
}
#endif

int main(int argc, char** argv) {
    assert(argc == 2);
    if (std::strcmp(argv[1], "rules") == 0) checkRules();
    else if (std::strcmp(argv[1], "armory") == 0) checkArmory();
    else if (std::strcmp(argv[1], "deal") == 0) checkDeal();
#ifdef TEST_EQUIPMENT_PERSONALITY
    else if (std::strcmp(argv[1], "personality") == 0) checkPersonality();
#endif
    else assert(false);
    return 0;
}
'''

with tempfile.TemporaryDirectory() as directory:
    cpp, binary = Path(directory) / 'trade.cpp', Path(directory) / 'trade'
    cpp.write_text(stub + '\n' + methods + '\n' + checks)
    subprocess.run(['g++', '-std=c++03', '-fno-exceptions', '-Wall', '-Wextra', '-Werror', '-pedantic',
                    '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-no-pie',
                    '-I', str(source_root), str(cpp), '-o', str(binary)], check=True)
    default_cases = ('rules', 'armory', 'deal')
    if has_personality:
        default_cases += ('personality',)
    for case in (options.case,) if options.case else default_cases:
        subprocess.run([str(binary), case], check=True, env=dict(os.environ,
                       ASAN_OPTIONS='detect_leaks=0:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))
        print(f'Equipment trade {case}: strict C++03, exceptions disabled, ASan/UBSan passed')
