#pragma once

#ifndef CIV4_AI_VECTOR_MEMORY_H
#define CIV4_AI_VECTOR_MEMORY_H

// XANA: 05-02-2026 Realism System for Civ4 Game Artificial Intelligence
/*	What an AI player remembers about the other players and what it makes of it.
	GameStateMemory		One remembered deed plus a snapshot of how things stood
						between the two players when it happened.
	DiplomacyProfile	The two things that an AI player keeps track of about
						each other player beyond its attitude:
						a long-term bond and trust.
	CvAIVectorMemory	One per AI player. Holds that player's memories and
						profiles and answers the question "what do I expect of
						them, given what they've done when things stood like
						they do now?"
	Game rules (what gets remembered, how the values are used) are in
	CvPlayerAI; this file only stores and retrieves.
	(The structs are here rather than in CvStructs.h because that header gets
	compiled before ScaledNum.h, i.e. can't use the 'scaled' type.) */

// The bond and trust scales range from -REALISM_SCALE to REALISM_SCALE
#define REALISM_SCALE (100)

struct GameStateMemory
{
	PlayerTypes eSubject;			// Who did it?
	AIMemoryContextTypes eContext;	// What kind of deed?
	// The memory count that the deed raised; NO_MEMORY if there is none
	MemoryTypes eMemory;
	int iTurn;						// When?
	/*	How good (positive) or bad (negative) the deed was for the player who
		remembers it, between -REALISM_SCALE and REALISM_SCALE. */
	int iOutcome;
	// Number of turns after which the memory has lost half of its vividness
	int iHalfLife;
	scaled arFeatures[NUM_MEMORY_FEATURE_TYPES]; // The snapshot

	GameStateMemory();
	// How strongly the memory is still felt on turn iCurrentTurn; between 0 and 1.
	scaled vividness(int iCurrentTurn) const;
	void read(FDataStreamBase* pStream);
	void write(FDataStreamBase* pStream) const;
};


struct DiplomacyProfile
{
	/*	Long-term bond (AmityTypes): our attitude averaged over a long time.
		Keeps us from treating an old friend like a stranger over one quarrel,
		or an old rival like a friend over one favor. */
	scaled rBond;
	/*	Trust (TrustLevelTypes): what we expect of them, judging by what they've
		done. Moves toward iTrustTarget at a pace that depends on our
		personality; drops at once when we're betrayed. */
	scaled rTrust;
	int iTrustTarget;
	/*	-1, 0 or 1: by how many attitude levels trust and bond currently tip
		our decisions. Stored b/c it takes more to start tipping them than to
		keep tipping them (no flip-flopping). */
	int iAttitudeShift;
	// The memory that weighs heaviest on our trust; for telling the player why.
	AIMemoryContextTypes eReasonContext; // NO_AI_MEMORY_CONTEXT if none
	MemoryTypes eReasonMemory;
	int iReasonOutcome;
	// XANA: 12-16-2026 Diplomatic surprise timing (ChatGPT)
	/*	Low byte: last observed conditions. Higher bits: peak immediate
		betrayal shock since then (CvPlayerAI::AI_perceiveEvent).
		Saved together so a reload cannot charge the same surprise twice. */
	unsigned int uiStateFlags;
	/*	Opening context. Further harm after a shock can use pre-count
		rapport in its own copy, without changing this snapshot. */
	scaled arSnapshot[NUM_MEMORY_FEATURE_TYPES];
	// XANA: 12-16-2026 Diplomatic surprise timing (ChatGPT)

	DiplomacyProfile() { reset(); }
	void reset();
	void read(FDataStreamBase* pStream);
	void write(FDataStreamBase* pStream) const;
};


class CvAIVectorMemory : private boost::noncopyable
{
public:
	CvAIVectorMemory();
	/*	rAttention: one weight per MemoryFeatureTypes. Says how much each part
		of the snapshot matters to this player when it compares situations.
		iSeed is only kept so that it can be looked up later. */
	void init(PlayerTypes eOwner, int iSeed, std::vector<scaled> const& rAttention);
	void uninit();
	bool isInitialized() const { return m_bInitialized; }
	int getSeed() const { return m_iSeed; }
	scaled getAttention(MemoryFeatureTypes eFeature) const
	{
		FAssertBounds(0, NUM_MEMORY_FEATURE_TYPES, eFeature);
		return m_arAttention[eFeature];
	}

	// Core API
	// rObservations is the snapshot. Returns the index of the new memory.
	int recordMemory(PlayerTypes eSubject, AIMemoryContextTypes eContext,
			MemoryTypes eMemory, std::vector<scaled> const& rObservations,
			int iOutcome, int iTurn, int iHalfLife);
	/*	What to expect of eSubject in a situation like rObservations, between
		-REALISM_SCALE (the worst) and REALISM_SCALE; 0 if we remember nothing
		about them. Every memory about eSubject counts: more if it is vivid,
		more if things stood then as they do now, twice if it is a bad memory.
		ppReason, if given, receives the memory that contributes the most
		in the direction of the result (NULL if none).
		Doesn't change any data and doesn't use random numbers. */
	int predictOutcome(PlayerTypes eSubject, std::vector<scaled> const& rObservations,
			int iTurn, GameStateMemory const** ppReason = NULL) const;
	/*	How alike two snapshots are in the eyes of this player:
		1 if identical, 0 if as different as can be. */
	scaled similarity(scaled const* arFeatures1, scaled const* arFeatures2) const;
	// The most recent memory about eSubject of the given kind; NULL if none.
	GameStateMemory* findLatest(PlayerTypes eSubject, AIMemoryContextTypes eContext);
	// XANA: 12-15-2026 Adaptive diplomatic memory retention (ChatGPT)
	/*	Expire faint deeds first. Protect up to iMinPerPlayer strongest survivors
		per relevant player, then share the remaining slots. The caller bounds
		the minimum so that all reservations fit. No mask means no reservations. */
	void forgetOldMemories(int iTurn, int iMinStrength, int iMaxMemories,
			int iMinPerPlayer = 0, bool const* abRelevant = NULL);
	// XANA: 12-15-2026 Adaptive diplomatic memory retention (ChatGPT)
	// Drops all memories about eSubject and resets the profile
	void forgetPlayer(PlayerTypes eSubject);
	int getNumMemories() const { return (int)m_aMemories.size(); }
	GameStateMemory const& getMemory(int iIndex) const
	{
		FAssertBounds(0, getNumMemories(), iIndex);
		return m_aMemories[iIndex];
	}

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
	bool m_bInitialized;
	PlayerTypes m_eOwner;
	int m_iSeed;
	scaled m_arAttention[NUM_MEMORY_FEATURE_TYPES];
	std::vector<GameStateMemory> m_aMemories; // Oldest first
	DiplomacyProfile m_aProfiles[MAX_CIV_PLAYERS];
};
// XANA: 05-02-2026 Realism System for Civ4 Game Artificial Intelligence

#endif
