#pragma once

#ifndef CV_LLM_DIPLO_TRANSPORT_H
#define CV_LLM_DIPLO_TRANSPORT_H

namespace LlmDiploTransport
{
	enum
	{
		MAX_HOST_BYTES = 253,
		MAX_MODEL_BYTES = 128,
		MAX_PROMPT_BYTES = 4096,
		MAX_TEXT_BYTES = 4096
	};

	// Snapshot from the XML defines. No game state is needed on the worker.
	struct Endpoint
	{
		char host[MAX_HOST_BYTES + 1];
		char model[MAX_MODEL_BYTES + 1];
		int port;
		bool allowPaid;
		bool useHttps;
	};

	bool isValidEndpoint(const Endpoint& kEndpoint);

	// Synchronous. Call on the worker, never the game or diplomacy UI thread.
	// textUtf8 must have room for MAX_TEXT_BYTES + 1 bytes. Returns its byte
	// count excluding the null terminator, or zero with empty text on failure.
	int request(const Endpoint& kEndpoint, const char* szPromptUtf8,
			char* szTextUtf8);
}

#endif
