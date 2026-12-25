#pragma once
#ifndef CV_SEED_SNAPSHOT_H
#define CV_SEED_SNAPSHOT_H

#include "CvSeedData.h"
#include <climits>
#include <cstring>
#include <cstdlib>

// XANA: 12-23-2026 Frozen cross-game history in CvGame (ChatGPT)
namespace Seed
{
	/* The caller writes a separate byte count before this section. Version 1:
	   "CvSH", format number, state, eleven counts, then each counted list
	   in Stage order, then the FNV-1a of all preceding bytes in this section.
	   Headers, counts and list sizes are little-endian 32-bit words.
	   Row integers use ZigZag then canonical unsigned LEB128 (1 to 5 bytes).
	   UTF-8 strings have a one-byte length and no terminator. WINS_ONLY
	   uniquely encodes bWinsOnly (seed rules v2; other states use v1).
	   Call SQLSeedData::validate before encoding and after decoding to
	   check UTF-8, row semantics, key ordering and references. */
	const int MAX_SNAPSHOT_BYTES = 12 * 1024 * 1024;

	namespace SnapshotCodec
	{
		typedef unsigned char Byte;
		typedef char WordWidth[(CHAR_BIT == 8 && UINT_MAX == 0xffffffffu &&
				INT_MAX == 2147483647 && INT_MIN == -2147483647 - 1) ? 1 : -1];
		typedef char VersionOneLayout[(NUM_LEADER_VALUES == 24 &&
				NUM_PAIR_VALUES == 17 && MAX_KEY_BYTES == 127) ? 1 : -1];

		inline unsigned int getWord(Byte const* p)
		{
			return static_cast<unsigned int>(p[0]) |
					(static_cast<unsigned int>(p[1]) << 8) |
					(static_cast<unsigned int>(p[2]) << 16) |
					(static_cast<unsigned int>(p[3]) << 24);
		}

		inline void putWord(Byte* p, unsigned int uiWord)
		{
			for (int i = 0; i < 4; i++)
			{
				p[i] = static_cast<Byte>(uiWord & 255u);
				uiWord >>= 8;
			}
		}

		inline unsigned int checksum(Byte const* p, int iBytes)
		{
			unsigned int uiHash = 2166136261u;
			for (int i = 0; i < iBytes; i++)
				uiHash = (uiHash ^ p[i]) * 16777619u;
			return uiHash;
		}

		inline bool validState(Stage const& k, std::string const& s)
		{
			if (k.bWinsOnly)
				return s == "WINS_ONLY";
			if (s == "SEEDED")
				return true;
			return (s.empty() || s == "OFF" || s == "NO_FILE" || s == "EMPTY" ||
					s == "REFUSED" || s == "FAILED") && k.labels.empty() &&
					k.leaders.empty() && k.pairs.empty() && k.victories.empty() &&
					k.endings.empty();
		}

		// With a null destination the same traversal measures the exact size.
		struct Writer
		{
			Writer(Byte* p, int iLimit) : data(p), size(0), limit(iLimit) {}
			Byte* data;
			int size, limit;

			bool number(int iValue)
			{
				if (limit - size < 4)
					return false;
				if (data != NULL)
					putWord(data + size, static_cast<unsigned int>(iValue));
				size += 4;
				return true;
			}
			bool value(int iValue)
			{
				// Form the magnitude without negating INT_MIN.
				unsigned int u = (iValue < 0 ? 2u * static_cast<unsigned int>(-1 - iValue) + 1u :
						2u * static_cast<unsigned int>(iValue));
				do
				{
					if (size >= limit)
						return false;
					if (data != NULL)
						data[size] = static_cast<Byte>((u & 127u) | (u >= 128u ? 128u : 0u));
					size++;
					u >>= 7;
				} while (u != 0);
				return true;
			}
			bool text(std::string const& s)
			{
				if (s.size() > static_cast<std::size_t>(MAX_KEY_BYTES))
					return false;
				int const n = static_cast<int>(s.size());
				if (limit - size < n + 1)
					return false;
				if (data != NULL)
				{
					data[size] = static_cast<Byte>(n);
					if (n > 0)
						std::memcpy(data + size + 1, s.c_str(), s.size());
				}
				size += n + 1;
				return true;
			}
			template<class T>
			bool list(std::vector<T> const& rows, int iMax, int)
			{
				return rows.size() <= static_cast<std::size_t>(iMax) &&
						number(static_cast<int>(rows.size()));
			}
		};

		struct Reader
		{
			Reader(Byte const* p, int n) : data(p), left(n) {}
			Byte const* data;
			int left;

			bool number(int& iValue)
			{
				if (left < 4)
					return false;
				unsigned int const u = getWord(data);
				// A cast of an out-of-range unsigned value to int is implementation-defined.
				iValue = (u <= static_cast<unsigned int>(INT_MAX) ?
						static_cast<int>(u) : -1 - static_cast<int>(~u));
				data += 4;
				left -= 4;
				return true;
			}
			bool value(int& iValue)
			{
				unsigned int u = 0;
				for (int shift = 0; shift <= 28 && left > 0; shift += 7)
				{
					unsigned int const part = *data++;
					left--;
					// No overflow, sixth byte or redundant last group.
					if ((shift == 28 && part > 15u) || (shift > 0 && part == 0))
						return false;
					u |= (part & 127u) << shift;
					if (part < 128u)
					{
						int const n = static_cast<int>(u >> 1);
						iValue = ((u & 1u) == 0 ? n : -1 - n);
						return true;
					}
				}
				return false;
			}
			bool text(std::string& s)
			{
				if (left < 1)
					return false;
				int const n = data[0];
				if (n > MAX_KEY_BYTES || left < n + 1)
					return false;
				s.assign(reinterpret_cast<char const*>(data + 1), static_cast<std::size_t>(n));
				data += n + 1;
				left -= n + 1;
				return true;
			}
			template<class T>
			bool list(std::vector<T>& rows, int iMax, int iMinBytes)
			{
				int n;
				if (!number(n) || n < 0 || n > iMax || n > left / iMinBytes ||
					static_cast<std::size_t>(n) > rows.max_size())
					return false;
				rows.resize(static_cast<std::size_t>(n));
				return true;
			}
		};

		// Const Stage for the writer, mutable temporary Stage for the reader.
		template<class Stream, class Rows>
		bool transfer(Stream& io, Rows& k)
		{
			if (!io.number(k.kCounts.iGamesAsked) || !io.number(k.kCounts.iMinTurns) ||
				!io.number(k.kCounts.iGamesSeen) || !io.number(k.kCounts.iGamesInHistory) ||
				!io.number(k.kCounts.iGamesUsed) || !io.number(k.kCounts.iGamesChanged) ||
				!io.number(k.kCounts.iGamesShort) || !io.number(k.kCounts.iGamesOld) ||
				!io.number(k.kCounts.iGamesBeyond) || !io.number(k.kCounts.iScope) ||
				!io.number(k.kCounts.iGamesOutside))
				return false;
			std::size_t i;
			if (!io.list(k.labels, MAX_LABELS, 2))
				return false;
			for (i = 0; i < k.labels.size(); i++)
			{
				if (!io.text(k.labels[i].szSeries) || !io.text(k.labels[i].szSeason))
					return false;
			}
			if (!io.list(k.leaders, MAX_LEADERS, 3 + NUM_LEADER_VALUES))
				return false;
			for (i = 0; i < k.leaders.size(); i++)
			{
				if (!io.text(k.leaders[i].szLeaderKey) ||
					!io.text(k.leaders[i].szPersonalityKey) || !io.value(k.leaders[i].iPlayed))
					return false;
				for (int j = 0; j < NUM_LEADER_VALUES; j++)
				{
					if (!io.value(k.leaders[i].aiValue[j]))
						return false;
				}
			}
			if (!io.list(k.pairs, MAX_PAIRS, 2 + NUM_PAIR_VALUES))
				return false;
			for (i = 0; i < k.pairs.size(); i++)
			{
				if (!io.value(k.pairs[i].iLeader) || !io.value(k.pairs[i].iOther))
					return false;
				for (int j = 0; j < NUM_PAIR_VALUES; j++)
				{
					if (!io.value(k.pairs[i].aiValue[j]))
						return false;
				}
			}
			if (!io.list(k.victories, MAX_VICTORIES, 8))
				return false;
			for (i = 0; i < k.victories.size(); i++)
			{
				if (!io.value(k.victories[i].iLeader) || !io.value(k.victories[i].iLabel) ||
					!io.text(k.victories[i].szCivKey) || !io.text(k.victories[i].szVictoryKey) ||
					!io.value(k.victories[i].iGamesEnabled) || !io.value(k.victories[i].iGamesRetired) ||
					!io.value(k.victories[i].iWins) || !io.value(k.victories[i].iWinsUnverified))
					return false;
			}
			if (!io.list(k.endings, MAX_ENDINGS, 2))
				return false;
			for (i = 0; i < k.endings.size(); i++)
			{
				if (!io.text(k.endings[i].szEndKey) || !io.value(k.endings[i].iGames))
					return false;
			}
			return true;
		}
	}

	// XANA: 12-24-2026 Check the save buffer before writing the section (ChatGPT)
	// The DLL uses the same C allocation policy for the encoded bytes as
	// CvGame::readLoopHistory. No partial section is passed to the stream.
	class SnapshotBuffer
	{
		SnapshotBuffer(SnapshotBuffer const&);
		SnapshotBuffer& operator=(SnapshotBuffer const&);
	public:
		SnapshotBuffer() : data(NULL), size(0) {}
		~SnapshotBuffer() { std::free(data); }
		SnapshotCodec::Byte* data;
		int size;
	};

	inline bool encodeSnapshot(Stage const& kStage, std::string const& szState,
		SnapshotBuffer& out)
	{
		if (!SnapshotCodec::validState(kStage, szState))
			return false;
		SnapshotCodec::Writer measure(NULL, MAX_SNAPSHOT_BYTES - 12);
		if (!measure.text(szState) || !SnapshotCodec::transfer(measure, kStage))
			return false;
		int const n = measure.size + 12;
		SnapshotCodec::Byte* p = static_cast<SnapshotCodec::Byte*>(
				std::malloc(static_cast<std::size_t>(n)));
		if (p == NULL)
			return false;
		std::memcpy(p, "CvSH", 4);
		SnapshotCodec::putWord(p + 4, 1u);
		SnapshotCodec::Writer write(p + 8, measure.size);
		if (!write.text(szState) || !SnapshotCodec::transfer(write, kStage) || write.size != measure.size)
		{
			std::free(p);
			return false;
		}
		SnapshotCodec::putWord(p + 8 + write.size, SnapshotCodec::checksum(p, 8 + write.size));
		std::free(out.data);
		out.data = p;
		out.size = n;
		return true;
	}

	// Convenience overload for the host fixtures that compare byte vectors.
	inline bool encodeSnapshot(Stage const& kStage, std::string const& szState,
		std::vector<unsigned char>& out)
	{
		SnapshotBuffer bytes;
		if (!encodeSnapshot(kStage, szState, bytes) ||
			static_cast<std::size_t>(bytes.size) > out.max_size())
			return false;
		out.assign(bytes.data, bytes.data + bytes.size);
		return true;
	}
	// XANA: 12-24-2026 Check the save buffer before writing the section (ChatGPT)

	// Reject a damaged section before allocating its lists. Never expose a partial result.
	inline bool decodeSnapshot(unsigned char const* p, int iSize, Stage& kStage,
		std::string& szState)
	{
		if (p == NULL || iSize < 12 || iSize > MAX_SNAPSHOT_BYTES ||
			std::memcmp(p, "CvSH", 4) != 0 || SnapshotCodec::getWord(p + 4) != 1u ||
			SnapshotCodec::getWord(p + iSize - 4) != SnapshotCodec::checksum(p, iSize - 4))
			return false;
		SnapshotCodec::Reader input(p + 8, iSize - 12);
		Stage k;
		std::string state;
		if (!input.text(state) || !SnapshotCodec::transfer(input, k) || input.left != 0)
			return false;
		k.bWinsOnly = (state == "WINS_ONLY");
		if (!SnapshotCodec::validState(k, state))
			return false;
		kStage.labels.swap(k.labels);
		kStage.leaders.swap(k.leaders);
		kStage.pairs.swap(k.pairs);
		kStage.victories.swap(k.victories);
		kStage.endings.swap(k.endings);
		kStage.kCounts = k.kCounts;
		kStage.bWinsOnly = k.bWinsOnly;
		szState.swap(state);
		return true;
	}
}
#endif // CV_SEED_SNAPSHOT_H
