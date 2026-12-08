#ifndef CV_LLM_DIPLO_PRODUCER_H
#define CV_LLM_DIPLO_PRODUCER_H

#include "CvEnums.h"

class CvDiplomacyInfo;

// Main-thread entry points. The worker sees only the endpoint and prompt bytes.
namespace LlmDiploProducer
{
	void queue(PlayerTypes eSpeaker, PlayerTypes eRecipient, DiploCommentTypes eComment,
		CvDiplomacyInfo const& kCue, char const* szAuthoredKey);
	void poll(int iGameTurn);
	void shutdown();
}

#endif
