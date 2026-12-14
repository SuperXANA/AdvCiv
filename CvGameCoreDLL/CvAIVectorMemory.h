#pragma once

#ifndef CIV4_AI_VECTOR_MEMORY_H
#define CIV4_AI_VECTOR_MEMORY_H

// XANA: 05-02-2026 Realism System for Civ4 Game Artificial Intelligence
/*	The "brain" of an AI player's diplomacy:
	GameStateMemory		One remembered event plus a snapshot of the game state
						at the time it happened.
	CvGameMemoryPool	Game-wide storage of all memories. Players refer to
						memories by their index in the pool.
	DiplomacyProfile	What one AI player feels about one other player
						(long-term bond, trust, emotion).
	CvAIVectorMemory	One per AI player. Knows which memories that player has,
						groups them by similarity of the game-state snapshot
						(locality-sensitive hashing) and owns the profiles.
	The structs are defined here rather than in CvStructs.h because CvStructs.h
	gets compiled before ScaledNum.h, i.e. can't use the 'scaled' type.
	Game rules (what gets remembered, how feelings change) are in CvPlayerAI;
	this file only stores and retrieves. */

// Values of the bond, trust and feeling scales range from -REALISM_SCALE to REALISM_SCALE
#define REALISM_SCALE (100)

struct GameStateMemory
{
	PlayerTypes eSubject;			// Who did it?
	PlayerTypes eWitness;			// Whom was it done to, who recorded it?
	AIMemoryContextTypes eContext;	// What kind of event?
	int iTurn;						// When?
	/*	How good (positive) or bad (negative) the event was for the witness,
		between -REALISM_SCALE and REALISM_SCALE. The absolute value says
		how much the event mattered given the state of the game at the time. */
	int iOutcome;
	/*	Number of turns after which the memory has lost half of its vividness.
		Set by the witness's personality. */
	int iHalfLife;
	int iRefCount;					// Number of players that know this memory
	bool bObsolete;					// The pool slot is free for reuse
	scaled arFeatures[NUM_MEMORY_FEATURE_TYPES]; // The snapshot

	GameStateMemory();
	// How strongly the memory is still felt on turn iCurrentTurn; between 0 and 1.
	scaled vividness(int iCurrentTurn) const;
	void read(FDataStreamBase* pStream);
	void write(FDataStreamBase* pStream) const;
};


class CvGameMemoryPool : private boost::noncopyable
{
public:
	CvGameMemoryPool() : m_iGeneration(0) {}
	// Returns the index of the stored memory. The reference count starts at 0.
	int add(GameStateMemory const& kMemory);
	// NULL if iIndex is invalid or the memory has been discarded
	GameStateMemory const* get(int iIndex) const;
	void addRef(int iIndex);
	// Discards the memory once nobody refers to it anymore
	void release(int iIndex);
	int size() const { return (int)m_aMemories.size(); }
	/*	Discards all memories. Pool indices handed out before are invalid
		afterwards; players can tell from the generation number. */
	void clear();
	int getGeneration() const { return m_iGeneration; }
	void read(FDataStreamBase* pStream);
	void write(FDataStreamBase* pStream) const;

private:
	std::vector<GameStateMemory> m_aMemories;
	std::vector<int> m_aiFreeSlots; // Indices of obsolete memories
	int m_iGeneration; // Number of times that the pool has been cleared
};


struct DiplomacyProfile
{
	/*	Long-term bond (AmityTypes). Follows our attitude slowly and
		jumps when something important happens. */
	scaled rAmity;
	/*	Trust (TrustLevelTypes). Moves toward iTrustTarget at a pace that
		depends on our personality; drops at once when we're betrayed. */
	scaled rTrust;
	/*	What they've done to us and for us, all things considered.
		Not tied to any particular situation. */
	scaled rTrackRecord;
	int iTrustTarget;		// Where rTrust is heading
	/*	What our memory says about situations like the current one;
		cached once per turn. */
	int iFeeling;
	// All of the above combined; cached once per turn. This is the hidden channel.
	int iDisposition;
	/*	-1, 0 or 1: by how many attitude levels the disposition currently tips
		our decisions. Stored b/c it takes a stronger disposition to start
		tipping them than to keep tipping them (no flip-flopping). */
	int iAttitudeShift;
	EmotionTypes eEmotion;
	int iEmotionIntensity;	// 0 to REALISM_SCALE (EmotionIntensityTypes)
	int iEmotionTimer;		// Turns until the emotion starts to fade
	/*	Remembers on/off conditions of the previous turn so that
		changes can be recorded as events */
	unsigned int uiStateFlags;
	/*	How things stood between us at the start of our turn. Events that
		happen during the turn are remembered along with this snapshot, i.e.
		with the situation before the event changed it. */
	scaled arSnapshot[NUM_MEMORY_FEATURE_TYPES];

	DiplomacyProfile() { reset(); }
	void reset();
	void read(FDataStreamBase* pStream);
	void write(FDataStreamBase* pStream) const;
};


class CvAIVectorMemory : private boost::noncopyable
{
public:
	CvAIVectorMemory();
	~CvAIVectorMemory() { uninit(); }
	/*	The seed decides which situations this player regards as similar.
		Should depend on the map, the leader personality and the player ID. */
	void init(PlayerTypes eOwner, int iSeed);
	void uninit();
	void reset(PlayerTypes eOwner, int iSeed)
	{
		uninit();
		init(eOwner, iSeed);
	}
	bool isInitialized() const { return m_bInitialized; }
	int getSeed() const { return m_iSeed; }

	// Core API
	/*	Stores a memory in the game-wide pool, makes it known to this player.
		Returns the pool index. rObservations is the game-state snapshot. */
	int recordMemory(PlayerTypes eSubject, AIMemoryContextTypes eContext,
			std::vector<scaled> const& rObservations, int iOutcome,
			int iTurn, int iHalfLife);
	/*	What to expect from eSubject in a situation like rObservations, judging
		by what this player remembers: between -REALISM_SCALE (the worst) and
		REALISM_SCALE. 0 if nothing relevant is remembered.
		AI_MEMORY_CONTEXT_GENERAL_KNOWLEDGE considers events of all kinds.
		Doesn't change any data and doesn't use random numbers, so it's safe
		to call from UI code. */
	int predictOutcome(PlayerTypes eSubject, AIMemoryContextTypes eContext,
			std::vector<scaled> const& rObservations, int iTurn) const;

	// Social Mechanics
	/*	(Not implemented in the first draft: will make the memories of this
		player known to eTarget, weighted by how much eTarget trusts us.) */
	void spreadGossip(PlayerTypes eTarget);
	/*	Drops the memories whose strength (absolute outcome times vividness)
		has faded below iMinStrength and, beyond that, the faintest ones
		until at most iMaxMemories remain. */
	void forgetOldMemories(int iTurn, int iMinStrength, int iMaxMemories);
	// Drops all memories about eSubject and resets the profile
	void forgetPlayer(PlayerTypes eSubject);
	int getNumMemories() const { return (int)m_aiKnown.size(); }

	DiplomacyProfile& profile(PlayerTypes ePlayer)
	{
		FAssertBounds(0, MAX_CIV_PLAYERS, ePlayer);
		return m_aProfiles[ePlayer];
	}
	DiplomacyProfile const& profile(PlayerTypes ePlayer) const
	{
		FAssertBounds(0, MAX_CIV_PLAYERS, ePlayer);
		return m_aProfiles[ePlayer];
	}

	// Save/Load
	void read(FDataStreamBase* pStream);
	void write(FDataStreamBase* pStream) const;

private:
	typedef std::map<int,std::vector<int> > KnowledgeMap;

	void initHyperplanes();
	// One bit per hyperplane: on which side of the plane does the snapshot lie?
	int getSignature(scaled const* arFeatures) const;
	static int getLSHHash(AIMemoryContextTypes eContext, int iSignature)
	{
		return ((static_cast<int>(eContext) << NUM_MEMORY_HYPERPLANE_TYPES) | iSignature);
	}
	void addToIndex(int iPoolIndex, GameStateMemory const& kMemory);
	/*	The index isn't saved; gets rebuilt from the pool when first needed
		after loading. (By then, the pool is sure to have been loaded too.) */
	void ensureIndex() const;
	void rebuildIndex();
	// False if the pool has been emptied or reloaded since we last used it
	bool isPoolInSync() const;
	void accumulate(int iHash, PlayerTypes eSubject, int iTurn, scaled rBucketWeight,
			scaled& rWeightedSum, scaled& rTotalWeight) const;

	bool m_bInitialized;
	bool m_bIndexDirty;
	PlayerTypes m_eOwner;
	int m_iSeed;
	int m_iPoolGeneration; // CvGameMemoryPool::getGeneration when our indices were valid
	// Pool indices of all memories that this player knows about
	std::vector<int> m_aiKnown;
	// (Maps LSH Hash -> List of pool indices)
	KnowledgeMap m_knowledge;
	scaled m_rHyperplanes[NUM_MEMORY_HYPERPLANE_TYPES * NUM_MEMORY_FEATURE_TYPES];
	DiplomacyProfile m_aProfiles[MAX_CIV_PLAYERS];
};
// XANA: 05-02-2026 Realism System for Civ4 Game Artificial Intelligence

#endif
