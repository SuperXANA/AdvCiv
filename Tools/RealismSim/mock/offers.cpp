// One translation unit so that all memory code sees the same mock game and hashes.
#define REALISM_OFFER_TEST
#include "CvAIVectorMemory.gen.cpp"
int g_iMockAsserts = 0;
int turnHash, pleaHash, turnCalls, pleaCalls;
#include "OfferImpl.gen.h"
#include "CyPlayer.gen.h"

static int failures;
#define CHECK(expr) do { if (!(expr)) { if (++failures <= 10) \
	printf("Offer check failed at line %d: %s\n", __LINE__, #expr); } } while (0)

static CvAIVectorMemory memory;
static CvPlayerAI& ai = players[0];
static PlayerTypes const human = (PlayerTypes)1;
static int const attitude[] = { -12, -4, 0, 4, 12 };
enum Relation { PEER, TEAM, OUR_MASTER, OUR_SUBJECT, VOLUNTARY_SUBJECT, OTHER_MASTER, FOREIGN_SUBJECT };

static void reset(int ordinary, int trust, Relation relation = PEER, int inherited = ATTITUDE_FRIENDLY)
{
	o = Offer();
	for (int i = 0; i < 3; ++i)
	{
		o.team[i] = o.master[i] = teams[i].id = (TeamTypes)i;
		players[i].id = (PlayerTypes)i;
		o.power[i] = 100;
	}
	if (relation == TEAM) o.team[1] = (TeamTypes)0;
	if (relation == OUR_MASTER) o.master[0] = (TeamTypes)1;
	if (relation == OTHER_MASTER) o.master[0] = (TeamTypes)2;
	if (relation == OUR_SUBJECT || relation == VOLUNTARY_SUBJECT) o.master[1] = (TeamTypes)0;
	if (relation == FOREIGN_SUBJECT) o.master[1] = (TeamTypes)2;
	o.capitulated[1] = (relation == OUR_SUBJECT || relation == FOREIGN_SUBJECT);
	o.inherited = attitude[inherited];
	o.helpThreshold = o.tributeThreshold = ATTITUDE_CAUTIOUS;
	o.met = 50;
	o.contact = 100;
	o.limited = -20;
	o.total = 36;
	turnHash = 1024;
	pleaHash = 181;
	ai.m_aiAttitude[human] = attitude[ordinary];
	// Seed even in mode 0 to catch accidental reads of a loaded profile.
	DiplomacyProfile& p = memory.profile(human);
	p.reset();
	p.rTrust = trust;
	p.rBond = ai.AI_getRapportValue(human);
	ai.AI_updateAttitudeShift(human, p);
}

typedef bool (CvPlayerAI::*Policy)(PlayerTypes, Items const&, Items const&, int, int, bool);
static Policy const current = &CvPlayerAI::AI_considerOffer;
static Policy const previous = &CvPlayerAI::beforeFix;
struct Result
{
	bool accepted;
	int demands, recent, demandUWAI, pleaUWAI, evaluations, turnRolls, pleaRolls;
	bool operator==(Result const& r) const
	{
		return accepted == r.accepted && demands == r.demands && recent == r.recent &&
			demandUWAI == r.demandUWAI && pleaUWAI == r.pleaUWAI &&
			evaluations == r.evaluations && turnRolls == r.turnRolls && pleaRolls == r.pleaRolls;
	}
};
static Result run(int amount, Policy policy = current, int item = TRADE_GOLD,
	bool hypothetical = false, int change = 1)
{
	Offer saved = o;
	turnCalls = pleaCalls = 0;
	o.cost = amount;
	bool ok = (ai.*policy)(human, Items(), Items(item), change, 0, hypothetical);
	Result r = { ok, o.demands, o.recent, o.demandCalls, o.pleaCalls, o.evaluations, turnCalls, pleaCalls };
	o = saved;
	return r;
}

// Exercise all ordinary/forced category pairs using a foreign capitulated requester.
// Where only one guard clears, the later denial and UWAI checks can still fail.
static void matrix()
{
	int const trust[] = { -50, -20, 0, 20, 50 };
	int const amount[] = { 100, 200, 225 };
	int cases = 0, gained = 0, lost = 0, peerGains = 0;
	for (int rel = PEER; rel <= FOREIGN_SUBJECT; ++rel)
	for (int f = 0; f < (rel == FOREIGN_SUBJECT ? 5 : 1); ++f)
	for (int a = 0; a < 5; ++a)
	for (int t = 0; t < 5; ++t)
	for (int h = 0; h < 5; ++h)
	for (int u = 0; u < 2; ++u)
	for (int item = 0; item < 2; ++item)
	for (int n = 0; n < 3; ++n)
	{
		reset(a, trust[t], (Relation)rel, f);
		o.helpThreshold = h;
		o.uwai = (u != 0);
		int kind = item ? TRADE_RESOURCES : TRADE_GOLD;
		Result now = run(amount[n], current, kind);
		Result old = run(amount[n], previous, kind);
		++cases;
		if (GC.mode < 2)
		{
			CHECK(now == old);
			CHECK(now == run(amount[n], &CvPlayerAI::vanilla, kind));
			continue;
		}
		int shift = (rel == PEER || rel == FOREIGN_SUBJECT || rel == OTHER_MASTER ? trust[t] / 50 : 0);
		CHECK(ai.AI_getAttitudeShift(human) == shift);
		int forced = rel == FOREIGN_SUBJECT ? f : a;
		bool plea = rel != OTHER_MASTER && range(forced + shift, 0, 4) > h;
		bool clear = range(a + shift, 0, 4) > h;
		if (shift == 0 || !plea || (a > h) == clear)
			CHECK(now == old);
		else
		{
			Result veto = clear ? old : now;
			CHECK(!veto.accepted && !veto.turnRolls && !veto.pleaUWAI && !veto.demandUWAI);
			CHECK((clear ? now : old).turnRolls == 2);
		}
		if (now.accepted && !old.accepted)
		{
			CHECK(rel == PEER || rel == FOREIGN_SUBJECT);
			if (rel == PEER) ++peerGains;
			++gained;
		}
		if (!now.accepted && old.accepted)
		{
			CHECK(rel == FOREIGN_SUBJECT);
			++lost;
		}
	}
	if (GC.mode == 2)
	{
		CHECK(peerGains == 48 && gained == 216 && lost == 24);
		printf("  Peers +%d/-0, foreign capitulated requesters +%d/-%d\n",
				peerGains, gained - peerGains, lost);
	}
	printf("Offer matrix mode %d: %d cases, %d gained, %d lost vs previous\n",
			GC.mode, cases, gained, lost);
}

static void regressions()
{
	bool active = GC.mode == 2;
	reset(ATTITUDE_CAUTIOUS, 50);
	o.uwai = true;
	CHECK(!run(225, previous).accepted);
	Result r = run(225);
	CHECK(r.accepted == active && r.pleaUWAI == active && r.demandUWAI == !active);
	CHECK(r.pleaRolls == active && !r.demands);
	CHECK(!run(250).accepted);
	if (!active)
	{
		o.uwai = false;
		CHECK(run(199).accepted && run(199).demands == 2 && !run(200).accepted);
		reset(ATTITUDE_PLEASED, -50);
		CHECK(run(199).accepted && !run(199).demands && !run(200).accepted);
		return;
	}

	// The same turn hash gates pleas and perturbs the local cap. The other hash
	// shortcuts UWAI only after the amount and treaty constraints have passed.
	CHECK(run(249).accepted && run(250).pleaUWAI == 0);
	o.grants = 30;
	CHECK(run(219).accepted && !run(220).accepted);
	o.grants = 0;
	o.contact = 0;
	CHECK(!run(1).accepted && run(1).turnRolls == 1);
	o.contact = 625; // sqrt(625) / 100 = 1/4
	turnHash = 511;
	CHECK(!run(1).accepted && !run(1).pleaUWAI);
	turnHash = 512;
	pleaHash = 511;
	o.limited = 5;
	CHECK(run(1).accepted && run(1).evaluations == 0);
	pleaHash = 512;
	CHECK(!run(1).accepted && run(1).evaluations == 1);
	o.sneak = true;
	CHECK(run(1).accepted && run(1).evaluations == 0);
	o.peace = true;
	CHECK(!run(1).accepted && !run(1).pleaRolls);
	o.helpAttitude = 1;
	CHECK(run(1).accepted && !run(1).pleaRolls);
	o.peace = o.sneak = false;
	o.cannotDeclare = true;
	CHECK(run(1).accepted && !run(1).pleaRolls);
	o.cannotDeclare = false;
	o.limited = -5;
	CHECK(run(100).accepted && !run(101).accepted); // inclusive UWAI limit
	o.contact = 10000;
	turnHash = 1024;
	pleaHash = 0;
	CHECK(!run(101).accepted && run(101).evaluations == 1);

	// A tribute decision and a plea decision solve different problems. A leader
	// who always denies voluntary help can still yield to a credible threat.
	reset(ATTITUDE_CAUTIOUS, 0);
	o.contact = 0;
	CHECK(run(100).accepted && run(100).demands == 2);
	reset(ATTITUDE_CAUTIOUS, 50);
	o.contact = 0;
	CHECK(!run(100).accepted && run(100).turnRolls == 1);
	reset(ATTITUDE_PLEASED, 0);
	o.contact = 0;
	CHECK(!run(100).accepted);
	reset(ATTITUDE_PLEASED, -50);
	o.contact = 0;
	CHECK(run(100).accepted && run(100).demands == 2);

	// Disliked partners can still extract tribute. UWAI bypasses the local cap.
	reset(ATTITUDE_PLEASED, -50);
	CHECK(run(149).accepted && !run(150).accepted);
	CHECK(run(149).demands == 2 && !run(150).demands);
	CHECK(!run(149, current, TRADE_GOLD, true).demands);
	o.uwai = true;
	CHECK(run(200).accepted && run(200).demandUWAI == 1 && !run(200).turnRolls);
	CHECK(!run(201).accepted);
	o.demands = 2;
	CHECK(!run(200).accepted);
	o.demands = 0;
	o.total = -1;
	CHECK(!run(1).accepted);
	o.total = 36;
	o.limited = 5;
	CHECK(!run(1).accepted);
	o.limited = -20;
	o.cannotDeclare = true;
	CHECK(!run(1).accepted);
	o.cannotDeclare = false;
	o.power[0] = 134;
	CHECK(!run(1).accepted && !run(1).demandUWAI);
	o.power[0] = 133;
	CHECK(run(1).accepted);
	reset(ATTITUDE_FURIOUS, 50);
	o.uwai = true;
	CHECK(!run(1).accepted && !run(1).evaluations); // ordinary Furious in UWAI
	reset(ATTITUDE_ANNOYED, -50);
	o.uwai = true;
	CHECK(run(1).accepted && run(1).demandUWAI == 1); // effective Furious only

	// Forced friendliness cannot stand in for genuine goodwill.
	reset(ATTITUDE_ANNOYED, 50, FOREIGN_SUBJECT);
	CHECK(!run(1).accepted && !run(1).turnRolls);
	reset(ATTITUDE_CAUTIOUS, 50, FOREIGN_SUBJECT);
	CHECK(!run(1, previous).accepted && run(1).accepted);
	reset(ATTITUDE_PLEASED, -50, FOREIGN_SUBJECT);
	CHECK(run(1, previous).accepted && !run(1).accepted);
	reset(ATTITUDE_CAUTIOUS, 50, OUR_MASTER);
	CHECK(!run(1).accepted && !run(1).turnRolls);
	o.recent = 1;
	CHECK(run(199, current, TRADE_RESOURCES).accepted);
	CHECK(!run(200, current, TRADE_RESOURCES).accepted);
	o.power[0] = 210;
	CHECK(run(99, current, TRADE_RESOURCES).accepted);
	CHECK(!run(100, current, TRADE_RESOURCES).accepted);
	o.power[0] = 100;
	o.warFocus = true;
	CHECK(run(999, current, TRADE_RESOURCES).accepted);
	o.warFocus = false;
	o.pact = true;
	CHECK(run(999, current, TRADE_RESOURCES).accepted);
	reset(ATTITUDE_PLEASED, 50, OUR_MASTER);
	o.contact = 0;
	o.uwai = true;
	CHECK(run(199).accepted && !run(199).pleaUWAI && !run(200).accepted);
	reset(ATTITUDE_PLEASED, 50, OUR_SUBJECT);
	CHECK(run(249).accepted && !run(250).accepted);
	CHECK(run(1, current, TRADE_RESOURCES, false, -1).accepted);
	reset(ATTITUDE_FRIENDLY, 50, OTHER_MASTER);
	CHECK(!run(1).accepted);
	reset(ATTITUDE_CAUTIOUS, 50, TEAM);
	o.contact = 0;
	o.uwai = true;
	CHECK(run(999).accepted && run(999).recent == 1 && !run(1000).accepted);
	CHECK(!run(999, current, TRADE_GOLD, true).recent);

	// Prior vetoes and the independent bond contribution still apply.
	reset(ATTITUDE_CAUTIOUS, 0);
	DiplomacyProfile& p = memory.profile(human);
	p.rBond = 50;
	ai.AI_updateAttitudeShift(human, p);
	CHECK(run(199).accepted && !run(199).demands && !run(200).accepted);
	o.land = true;
	CHECK(run(599).accepted && !run(600).accepted);
	o.denied = true;
	CHECK(!run(1).accepted);
	o.denied = false;
	o.inconsistent = true;
	CHECK(!run(1).accepted);
	o.inconsistent = false;
	o.atWar = true;
	CHECK(!run(1).accepted);
	o.atWar = false;
	o.plan = true;
	CHECK(!run(1).accepted);
	o.plan = false;
	o.recent = 1;
	CHECK(!run(1).accepted);
	o.recent = 0;
	CHECK(!run(1, current, TRADE_RESOURCES, false, 0).accepted);
	o.land = false;
	memory.uninit();
	CHECK(run(199).demands == 2 && !run(200).accepted);
}

// Feed the Python screen the values returned by the real wrapper methods.
// At cost 1 with equal powers and UWAI off, every demand succeeds and writes
// demand memory. A failed unforced goodwill check still counts as a plea.
static void buttons()
{
	CyPlayer donor = { &ai }, empty = { NULL };
	CHECK(empty.AI_getEffectiveAttitude(human) == NO_ATTITUDE);
	CHECK(empty.AI_getHelpRequestAttitudeThreshold() == NO_ATTITUDE);
	CHECK(donor.AI_getEffectiveAttitude(-1) == NO_ATTITUDE);
	CHECK(donor.AI_getEffectiveAttitude(MAX_PLAYERS) == NO_ATTITUDE);
	CHECK(donor.AI_getEffectiveAttitude(0) == NO_ATTITUDE);
	Relation const relations[] = { PEER, OUR_MASTER, OUR_SUBJECT, FOREIGN_SUBJECT };
	for (int i = 0; i < 4; ++i)
	for (int a = 0; a < NUM_ATTITUDE_TYPES; ++a)
	for (int t = -50; t <= 50; t += 50)
	for (int h = NO_ATTITUDE; h < NUM_ATTITUDE_TYPES; ++h)
	{
		reset(a, t, relations[i]);
		o.helpThreshold = h;
		int ordinary = donor.AI_getAttitude(human);
		int effective = donor.AI_getEffectiveAttitude(human);
		int threshold = donor.AI_getHelpRequestAttitudeThreshold();
		CHECK(threshold == (GC.mode == 2 ? h : ATTITUDE_CAUTIOUS));
		CHECK(effective == ai.AI_getEffectiveAttitude(human));
		Result r = run(1);
		printf("%d %d %d %d %d %d\n", relations[i] == OUR_MASTER, ordinary,
				effective, threshold, r.demands > 0, r.accepted);
	}
}

int main(int argc, char** argv)
{
	bool const showButtons = (argc == 3 && std::string(argv[2]) == "--buttons");
	if (argc != 2 && !showButtons) return 2;
	GC.mode = atoi(argv[1]); // AI_getRealismMode caches its first read.
	ai.m_pMemory = &memory;
	memory.init((PlayerTypes)0, 1, vector<scaled>(NUM_MEMORY_FEATURE_TYPES, scaled(1)));
	if (showButtons)
	{
		buttons();
		return failures || g_iMockAsserts ? 1 : 0;
	}
	matrix();
	regressions();
	printf("Offer mode %d: %d failures, %d asserts\n", GC.mode, failures, g_iMockAsserts);
	return failures || g_iMockAsserts ? 1 : 0;
}
