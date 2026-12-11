#ifndef REMEMBERED_CONFLICT_STORE_H
#define REMEMBERED_CONFLICT_STORE_H

#include <cstddef>
#include <map>
#include <string>
#include <utility>
#include <vector>

// The keys are XML personality Type strings, in the direction agent -> target.
namespace RememberedConflictStore
{
	typedef std::pair<std::string, std::string> Pair;
	typedef std::map<Pair, int> Snapshot;
#ifdef _MSC_VER
	typedef __int64 SignedWide;
#else
	typedef long long SignedWide;
#endif

	struct WarEvent
	{
		WarEvent()
		: declarationTurn(-1), evaluationTurn(-1), warPlan(-1), utility(0),
		  hasUtility(false), primary(false), sponsored(false), randomEvent(false) {}

		Pair personalities;
		int declarationTurn, evaluationTurn, warPlan, utility;
		bool hasUtility, primary, sponsored, randomEvent;
	};

	void newGameID(std::string& out);
	// Combine comparable declarations within one game before applying the +/-50 cap.
	int perGameScore(SignedWide sum, int count);
	// A successful snapshot is fixed for the lifetime of the importing game.
	bool loadSnapshot(std::string const& currentGameID, int weightPercent,
			Snapshot& out, char const* path = NULL);
	// One atomic, first-completion-wins transaction, including all declaration details.
	bool finishGame(std::string const& gameID, std::map<Pair, int> const& perGameScores,
			std::vector<WarEvent> const& events, char const* path = NULL);
}

#endif
