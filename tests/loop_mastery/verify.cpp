// Standalone host harness. The DLL builds CvLoopMastery.cpp with its real PCH.
#include "CvLoopMastery.h"
#include <iostream>
#include <cassert>
using namespace LoopMastery;
using namespace std;

int main()
{
	Summary totals;
	Game g;
	int n, m;
	// Test tokens are ASCII without spaces, "." encodes the absent field.
	for (;;)
	{
		cin >> ws;
		if (cin.eof())
			break;
		if (!(cin >> g.iArchiveID >> g.szEnd >> g.szVictory >> g.iWinner >> n >> m)
			|| n < 1 || n > 4096 || m < 0 || m > 128)
			return 4;
		if (g.szVictory == ".")
			g.szVictory.clear();
		g.aPlayers.resize(n);
		g.aszEnabled.resize(m);
		for (int i = 0; i < n; ++i)
		{
			Participant& p = g.aPlayers[i];
			cin >> p.szLeader >> p.iID >> p.iTeamLeader >> p.iAlive;
		}
		for (int j = 0; j < m; ++j)
			cin >> g.aszEnabled[j];
		if (!cin || !totals.add(g))
			return totals.result() == NULL ? 2 : 3;
	}
	if (!cin.eof())
		return 4;
	Leaders const& ls = *totals.result();
	for (Leaders::const_iterator i = ls.begin(); i != ls.end(); ++i)
	{
		cout << i->first << " " << i->second.iGames << "\n";
		Routes const& rs = i->second.routes;
		for (Routes::const_iterator j = rs.begin(); j != rs.end(); ++j)
		{
			Route const& r = j->second;
			cout << i->first << " " << j->first << " " << r.iEnabled << " "
				<< r.iRetiredEnabled << " " << r.iWins << " " << r.iUnverifiedWins << "\n";
		}
	}
	set<string> req;
	req.insert("C"); req.insert("D"); req.insert("Q");
	Progress a;
	assert(a.apply(REQUIRED_WIN, "C", req) && a.apply(REQUIRED_WIN, "D", req));
	assert(a.apply(REQUIRED_WIN, "C", req) && a.aszRun.size() == 2 && a.aszRun[0] == "D");
	assert(a.apply(NEUTRAL, "", req) && !a.apply(REQUIRED_WIN, "X", req));
	assert(a.apply(REQUIRED_WIN, "Q", req) && a.bStrictAward && a.bCollectionAward);
	assert(a.apply(LOSS, "", req) && a.aszRun.empty() && a.bStrictAward && a.bCollectionAward);
	Progress b;
	assert(b.apply(REQUIRED_WIN, "C", req) && b.apply(FORFEIT, "", req));
	assert(b.apply(REQUIRED_WIN, "D", req) && b.apply(REQUIRED_WIN, "Q", req));
	assert(!b.bStrictAward && b.bCollectionAward && b.apply(OTHER_WIN, "", req) && b.aszRun.empty());
	return 0;
}
