#pragma once

#ifndef CV_SEED_DATA_H
#define CV_SEED_DATA_H

// XANA: 12-23-2026 The seed in the game's database (Claude)
/*	The seed of a game before it is written: plain rows, as the reader of
	the cross-save file has summed them (CvDatabaseManager::readSeed), for
	SQLSeedData to check and to write into the tables of schema version 5
	(CvGameDatabaseSchema.h, where each column is explained; see also
	docs/SQLiteGameDatabase.md).
	A row is named by its place in its list: the leader row with index 3 is
	iSeedLeaderID 3. The lists are in the order of their keys, so that the
	same file gives the same rows in the same order.
	Standard C++ only, and no other header of the DLL: the reader works on a
	connection of its own, apart from the game's classes. */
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
			iRowsDropped(0) {}
		int iGamesAsked;
		int iMinTurns;
		int iGamesSeen;
		int iGamesInHistory;
		int iGamesUsed;
		int iGamesChanged;
		int iGamesShort;
		int iGamesOld;
		int iRowsDropped;
	};

	struct Stage
	{
		Counts kCounts;
		std::vector<Label> labels;
		std::vector<Leader> leaders;
		std::vector<Pair> pairs;
		std::vector<Victory> victories;
		std::vector<Ending> endings;
	};

	/*	The most rows that a seed may have, and the most bytes that its rows
		are reckoned to take in the game's database (rowBytes). A summary
		beyond any of them is not cut down: that game gets no seed, and its
		row in SeedInfo says so. The whole database of a game may have 16 MiB;
		a seed of 52 leaders, played in two ways each, with every pair among
		them and seven kinds of victory, stays below 1 MiB. */
	const int MAX_LABELS = 1024;
	const int MAX_LEADERS = 4096;
	const int MAX_PAIRS = 65536;
	const int MAX_VICTORIES = 65536;
	const int MAX_ENDINGS = 64;
	const int MAX_BYTES = 4 * 1024 * 1024;
}
// XANA: 12-23-2026 The seed in the game's database (Claude)

#endif // CV_SEED_DATA_H
