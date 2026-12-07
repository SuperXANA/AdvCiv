#ifndef CV_LLM_DIPLO_JSON_H
#define CV_LLM_DIPLO_JSON_H

// Allocation-free JSON framing for the WinINet worker. Capacities include the
// trailing NUL. Both functions return the written byte count, or 0 on failure.
namespace LlmDiploJson
{
	int buildRequest(const char* modelUtf8, const char* promptUtf8, char* body, int capacity);
	int parseResponse(const char* body, int length, char* textUtf8, int capacity);
}

#endif
