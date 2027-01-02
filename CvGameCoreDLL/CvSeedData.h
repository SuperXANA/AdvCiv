#pragma once

#ifndef CV_SEED_DATA_H
#define CV_SEED_DATA_H

/*	CvGame owns the archived summary for this game. CvDatabaseManager::readSeed
	builds it once. SQLSeedData::validate checks it without querying SQLite.
	CvSeedSnapshot.h stores the fields directly in the save stream.
	A row is named by its place in its list: the leader row with index 3 is
	iSeedLeaderID 3. The lists are in the order of their keys, so that the
	same file gives the same rows in the same order.
	Standard C++ only, and no other header of the DLL: the reader works on a
	connection of its own, apart from the game's classes. */
#include <cstddef>
#include <string>
#include <vector>

namespace Seed
{
	// Who played the participants that a leader row counts (szPlayedKey)
	enum PlayedTypes
	{
		PLAYED_AI,		// a person for at most a tenth of its turns
		PLAYED_PLAYER,	// a person for at least nine tenths of its turns
		PLAYED_MIXED,	// between the two
		NUM_PLAYED_TYPES
	};

	// XANA: 12-23-2026 The seed is of the game's own series and season (Claude)
	/*	Which past games the leader rows, the pairs and the endings of a
		seed are about, by their two labels (series and season; a game
		without a label has none, and "none" is equal only to "none"). The
		victory rows are of every game, apart by labels, whatever this
		says. */
	enum ScopeTypes
	{
		SCOPE_SEASON,	// the games with the new game's series and season
		SCOPE_SERIES,	// the games with its series, of any season
		SCOPE_ALL,		// every game of the mod and ruleset
		NUM_SCOPE_TYPES
	};
	// XANA: 12-23-2026 The seed is of the game's own series and season (Claude)

	// The numbers of a leader row, in the order of the columns of SeedLeader
	enum LeaderValueTypes
	{
		LEADER_APPEARANCES, LEADER_WINS, LEADER_ELIMINATIONS, LEADER_CONQUESTS,
		LEADER_SCORE_SUM, LEADER_SCORE_COUNT, LEADER_TURNS_PLAYER, LEADER_TURNS_AI,
		LEADER_DECLARED_DIRECT, LEADER_DECLARED_HIRED, LEADER_DECLARED_OTHER,
		LEADER_RECEIVED_DIRECT, LEADER_RECEIVED_HIRED, LEADER_RECEIVED_OTHER,
		LEADER_WARS_WON, LEADER_WARS_LOST,
		LEADER_DECLARER_UTILITY_SUM, LEADER_DECLARER_UTILITY_COUNT,
		LEADER_DECLARER_BASE_SUM, LEADER_DECLARER_BASE_COUNT,
		LEADER_TARGET_UTILITY_SUM, LEADER_TARGET_UTILITY_COUNT,
		LEADER_TARGET_BASE_SUM, LEADER_TARGET_BASE_COUNT,
		NUM_LEADER_VALUES
	};

	// The numbers of a pair row, in the order of the columns of SeedPair
	enum PairValueTypes
	{
		PAIR_GAMES_TOGETHER, PAIR_GAMES_MET,
		PAIR_WARS_DIRECT, PAIR_WARS_HIRED, PAIR_WARS_OTHER,
		PAIR_CAPITULATIONS, PAIR_CONQUESTS, PAIR_VOTE_SUM, PAIR_VOTE_COUNT,
		PAIR_DECLARER_UTILITY_SUM, PAIR_DECLARER_UTILITY_COUNT,
		PAIR_DECLARER_BASE_SUM, PAIR_DECLARER_BASE_COUNT,
		PAIR_TARGET_UTILITY_SUM, PAIR_TARGET_UTILITY_COUNT,
		PAIR_TARGET_BASE_SUM, PAIR_TARGET_BASE_COUNT,
		NUM_PAIR_VALUES
	};

	// (An empty label, and an empty personality key, is "none": NULL in the table.)
	struct Label
	{
		std::string szSeries;
		std::string szSeason;
	};

	struct Leader
	{
		Leader() : iPlayed(PLAYED_AI)
		{
			for (int i = 0; i < NUM_LEADER_VALUES; i++)
				aiValue[i] = 0;
		}
		std::string szLeaderKey;
		std::string szPersonalityKey;
		/*	A PlayedTypes. An int, so that a value outside the three kinds
			can be told and refused (SQLSeedData::validate) without the
			program having read an enum that holds none of its values. */
		int iPlayed;
		int aiValue[NUM_LEADER_VALUES];
	};

	struct Pair
	{
		Pair() : iLeader(-1), iOther(-1)
		{
			for (int i = 0; i < NUM_PAIR_VALUES; i++)
				aiValue[i] = 0;
		}
		int iLeader; // (places in the list of leader rows)
		int iOther;
		int aiValue[NUM_PAIR_VALUES];
	};

	struct Victory
	{
		Victory() : iLeader(-1), iLabel(-1), iGamesEnabled(0), iGamesRetired(0),
			iWins(0), iWinsUnverified(0) {}
		int iLeader; // (a place in the list of leader rows)
		int iLabel; // (a place in the list of labels)
		std::string szCivKey;
		std::string szVictoryKey;
		int iGamesEnabled;
		int iGamesRetired;
		int iWins;
		int iWinsUnverified;
	};

	struct Ending
	{
		Ending() : iGames(0) {}
		std::string szEndKey;
		int iGames;
	};

	// The one row of table SeedInfo, but for its state and the version of the rules
	struct Counts
	{
		Counts() : iGamesAsked(0), iMinTurns(0), iGamesSeen(0), iGamesInHistory(0),
			iGamesUsed(0), iGamesChanged(0), iGamesShort(0), iGamesOld(0),
			iGamesBeyond(0), iScope(SCOPE_SEASON), iGamesOutside(0) {}
		int iGamesAsked;
		int iMinTurns;
		int iGamesSeen;
		int iGamesInHistory;
		int iGamesUsed;
		int iGamesChanged;
		int iGamesShort;
		int iGamesOld;
		int iGamesBeyond; // not looked at: older than the games that the reader takes
		// XANA: 12-23-2026 The seed is of the game's own series and season (Claude)
		int iScope; // what was asked: a ScopeTypes
		int iGamesOutside; // in the victory history, but with other labels than the scope takes
		// XANA: 12-23-2026 The seed is of the game's own series and season (Claude)
	};

	struct Stage
	{
		Stage() : bWinsOnly(false) {}
		/* Only when full victory detail exceeds the budget. The strategy
		   rows stay complete. Every credited key keeps both win counts.
		   Enabled and retired counts are unavailable (-1) in this mode. */
		bool bWinsOnly;
		Counts kCounts;
		std::vector<Label> labels;
		std::vector<Leader> leaders;
		std::vector<Pair> pairs;
		std::vector<Victory> victories;
		std::vector<Ending> endings;

		// All keys use the byte order checked by SQLSeedData::validate.
		// A miss means absent from this snapshot, not necessarily never seen.
		int findLeader(std::string const& szLeader, std::string const& szPersonality,
			int iPlayed) const
		{
			int lo = 0, hi = static_cast<int>(leaders.size());
			while (lo < hi)
			{
				int const mid = lo + (hi - lo) / 2;
				Leader const& k = leaders[mid];
				int cmp = k.szLeaderKey.compare(szLeader);
				if (cmp == 0) cmp = k.szPersonalityKey.compare(szPersonality);
				if (cmp == 0 && k.iPlayed == iPlayed) return mid;
				if (cmp < 0 || (cmp == 0 && k.iPlayed < iPlayed)) lo = mid + 1;
				else hi = mid;
			}
			return -1;
		}

		int findLabel(std::string const& szSeries, std::string const& szSeason) const
		{
			int lo = 0, hi = static_cast<int>(labels.size());
			while (lo < hi)
			{
				int const mid = lo + (hi - lo) / 2;
				Label const& k = labels[mid];
				int cmp = k.szSeries.compare(szSeries);
				if (cmp == 0) cmp = k.szSeason.compare(szSeason);
				if (cmp == 0) return mid;
				if (cmp < 0) lo = mid + 1;
				else hi = mid;
			}
			return -1;
		}

		// Direction matters. Ask separately for A -> B and B -> A.
		Pair const* findPair(int iLeader, int iOther) const
		{
			int lo = 0, hi = static_cast<int>(pairs.size());
			while (lo < hi)
			{
				int const mid = lo + (hi - lo) / 2;
				Pair const& k = pairs[mid];
				if (k.iLeader == iLeader && k.iOther == iOther) return &k;
				if (k.iLeader < iLeader || (k.iLeader == iLeader && k.iOther < iOther))
					lo = mid + 1;
				else hi = mid;
			}
			return NULL;
		}

		Victory const* findVictory(int iLeader, int iLabel, std::string const& szCiv,
			std::string const& szVictory) const
		{
			int lo = 0, hi = static_cast<int>(victories.size());
			while (lo < hi)
			{
				int const mid = lo + (hi - lo) / 2;
				Victory const& k = victories[mid];
				int cmp = 0;
				if (k.iLeader != iLeader) cmp = (k.iLeader < iLeader ? -1 : 1);
				else if (k.iLabel != iLabel) cmp = (k.iLabel < iLabel ? -1 : 1);
				else
				{
					cmp = k.szCivKey.compare(szCiv);
					if (cmp == 0) cmp = k.szVictoryKey.compare(szVictory);
				}
				if (cmp == 0) return &k;
				if (cmp < 0) lo = mid + 1;
				else hi = mid;
			}
			return NULL;
		}
	};

	// Shared estimate. The archive reader can link without the game SQL commands.
	inline int rowBytes(Seed::Stage const& kStage)
	{
		/*	(Each list is within its limit when validate asks; the sum then
			stays far below what an int holds.) */
		std::size_t iBytes = 0;
		for (std::size_t i = 0; i < kStage.labels.size(); i++)
			iBytes += 16 + kStage.labels[i].szSeries.length() + kStage.labels[i].szSeason.length();
		for (std::size_t i = 0; i < kStage.leaders.size(); i++)
		{
			// (the keys twice: the table and its index)
			iBytes += 24 + 4 * Seed::NUM_LEADER_VALUES + 2 * (kStage.leaders[i].szLeaderKey.length() +
					kStage.leaders[i].szPersonalityKey.length() + 6);
		}
		iBytes += kStage.pairs.size() * static_cast<std::size_t>(12 + 8 + 4 * Seed::NUM_PAIR_VALUES);
		for (std::size_t i = 0; i < kStage.victories.size(); i++)
		{
			iBytes += 12 + 8 + 16 + kStage.victories[i].szCivKey.length() +
					kStage.victories[i].szVictoryKey.length();
		}
		for (std::size_t i = 0; i < kStage.endings.size(); i++)
			iBytes += 16 + kStage.endings[i].szEndKey.length();
		return (iBytes > static_cast<std::size_t>(0x7fffffff) ? 0x7fffffff : static_cast<int>(iBytes));
	}

	// XANA: 01-02-2027 Whether the machines of a network game agree (Claude)
	/*	What the machines of a network game tell each other once the game has its
		history, for the log (CvGame::compareLoopReceipt). */
	enum ReceiptValueTypes
	{
		RECEIPT_SYNC_SEED, RECEIPT_MAP_SEED, // the two that the recall rolls with
		RECEIPT_HISTORY_HASH, RECEIPT_HISTORY_BYTES,
		RECEIPT_RECORD, // whether the machine has the game in its database
		RECEIPT_COMMANDS, RECEIPT_DIGEST, // of the database
		NUM_RECEIPT_VALUES
	};
	// XANA: 01-02-2027 Whether the machines of a network game agree (Claude)

	/*	What the game asks of the reader of the cross-save file
		(CvDatabaseManager::readSeed). */
	struct Request
	{
		Request() : iModID(0), iGames(0), iMinTurns(0), iScope(SCOPE_SEASON), bWritable(true),
			iBusyMilliseconds(2000) {}
		int iModID; // (SAVE_VERSION of the XML; GameSettings.iModID)
		std::string szRulesetKey; // (SQL_RULESET_KEY)
		std::string szGameID; // The new game's own ID: its record does not count
		int iGames; // The N of the window: the newest N games; -1: every game
		int iMinTurns; // A game of this many turns or fewer is passed over; 0: none is
		// XANA: 12-23-2026 The seed is of the game's own series and season (Claude)
		/*	The new game's own labels as its settings row has them (empty:
			none), and how far the window goes by them (a ScopeTypes). */
		std::string szSeries;
		std::string szSeason;
		int iScope;
		// XANA: 12-23-2026 The seed is of the game's own series and season (Claude)
		/*	Whether the file may be opened for writing, which lets SQLite
			put right what a write that died has left (a journal). False
			where the player has switched the archive's writes off: the
			file is then opened for reading only. Nothing is written to
			the file's tables either way. */
		bool bWritable;
		int iBusyMilliseconds; // How long to wait for another program that holds the file
	};

	/*	The most rows that a seed may have, and the most bytes that its rows
		are estimated to cost under the original Build B budget (rowBytes). If full victory detail
		does not fit, the reader tries the complete win projection once.
		If that also fails, no seed is published. The whole database of a game may have 16 MiB;
		a seed of 52 leaders, played in two ways each, with every pair among
		them and seven kinds of victory, stays below 1 MiB. */
	const int MAX_LABELS = 1024;
	const int MAX_LEADERS = 4096;
	const int MAX_PAIRS = 65536;
	const int MAX_VICTORIES = 65536;
	const int MAX_ENDINGS = 64;
	const int MAX_BYTES = 4 * 1024 * 1024;
	// XANA: 12-23-2026 The reader of the seed (Claude)
	/*	The most bytes of a key (of a leader, a personality, a civilization,
		a victory, an ending) and of a label: what a command takes as one
		text value (MAX_SQLCOMMAND_TEXT_LENGTH; CvSQLStructs.cpp checks that
		the two are the same when it is compiled). */
	const int MAX_KEY_BYTES = 127;
}
// XANA: 12-23-2026 The seed in the game's database (Claude)

#endif // CV_SEED_DATA_H
