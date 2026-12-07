#include "CvLlmDiploEndpoint.h"

#include <cassert>
#include <cstring>
#include <iostream>

int main()
{
	const char* const aszLocal[] =
	{
		"127.0.0.0", "127.0.0.1", "127.255.255.255",
		"10.0.0.0", "10.255.255.255",
		"172.16.0.0", "172.31.255.255",
		"192.168.0.0", "192.168.255.255"
	};
	for (unsigned int i = 0; i < sizeof(aszLocal) / sizeof(aszLocal[0]); ++i)
	{
		unsigned long ip = 0;
		assert(LlmDiploEndpoint::parseIpv4(aszLocal[i], ip));
		assert(LlmDiploEndpoint::isLocalOrPrivateIpv4(ip));
	}

	const char* const aszPublic[] =
	{
		"0.0.0.0", "9.255.255.255", "11.0.0.0",
		"126.255.255.255", "128.0.0.0",
		"172.15.255.255", "172.32.0.0",
		"192.167.255.255", "192.169.0.0",
		"169.254.1.1", "100.64.0.1", "1.1.1.1", "255.255.255.255"
	};
	for (unsigned int i = 0; i < sizeof(aszPublic) / sizeof(aszPublic[0]); ++i)
	{
		unsigned long ip = 0;
		assert(LlmDiploEndpoint::parseIpv4(aszPublic[i], ip));
		assert(!LlmDiploEndpoint::isLocalOrPrivateIpv4(ip));
	}

	const char* const aszNotLiteral[] =
	{
		"127.1", "127.0.0.01", "2130706433", "0x7f.0.0.1",
		"127.0.0.256", "127.0.0.1.", "127.0.0.1x", "127.0.0.",
		"127..0.1", ".127.0.0.1", "::1", ""
	};
	for (unsigned int i = 0; i < sizeof(aszNotLiteral) / sizeof(aszNotLiteral[0]); ++i)
	{
		unsigned long ip = 0;
		assert(!LlmDiploEndpoint::parseIpv4(aszNotLiteral[i], ip));
	}

	LlmDiploTransport::Endpoint endpoint = { "localhost", "the/model", 8080, false, false };
	assert(LlmDiploEndpoint::isValid(endpoint));
	std::strcpy(endpoint.host, "llm-box.localdomain.");
	assert(LlmDiploEndpoint::isValid(endpoint));
	std::strcpy(endpoint.host, "127.0.0.1");
	assert(LlmDiploEndpoint::isValid(endpoint));
	const char* const aszBadHost[] =
	{
		"", " https.example.org", "http://127.0.0.1", "127.0.0.1:8080",
		"lan.local/path", "lan.local?query", "test@example.org", "host#fragment",
		"a%0D%0A", "a\r\nb", "a\\b", ".host", "host..", "foo.-bar", "foo-.bar",
		"a_b", "::1", "[::1]"
	};
	for (unsigned int i = 0; i < sizeof(aszBadHost) / sizeof(aszBadHost[0]); ++i)
	{
		std::strcpy(endpoint.host, aszBadHost[i]);
		assert(!LlmDiploEndpoint::isValid(endpoint));
	}

	std::memset(endpoint.host, 'a', 64);
	endpoint.host[64] = '\0';
	assert(!LlmDiploEndpoint::isValid(endpoint));
	endpoint.host[63] = '\0';
	assert(LlmDiploEndpoint::isValid(endpoint));
	std::memset(endpoint.host, 'a', sizeof(endpoint.host));
	for (int i = 63; i < LlmDiploTransport::MAX_HOST_BYTES; i += 64)
		endpoint.host[i] = '.';
	assert(!LlmDiploEndpoint::isValid(endpoint)); // Not null-terminated
	endpoint.host[LlmDiploTransport::MAX_HOST_BYTES] = '\0';
	assert(LlmDiploEndpoint::isValid(endpoint));

	endpoint.port = 1;
	assert(LlmDiploEndpoint::isValid(endpoint));
	endpoint.port = 65535;
	assert(LlmDiploEndpoint::isValid(endpoint));
	endpoint.port = 65536;
	assert(!LlmDiploEndpoint::isValid(endpoint));
	endpoint.port = 0;
	assert(!LlmDiploEndpoint::isValid(endpoint));
	endpoint.port = -1;
	assert(!LlmDiploEndpoint::isValid(endpoint));

	endpoint.port = 8080;
	std::strcpy(endpoint.model, "");
	assert(!LlmDiploEndpoint::isValid(endpoint));
	std::strcpy(endpoint.model, "model\n");
	assert(!LlmDiploEndpoint::isValid(endpoint));
	std::memset(endpoint.model, 'm', sizeof(endpoint.model));
	assert(!LlmDiploEndpoint::isValid(endpoint)); // Not null-terminated
	endpoint.model[LlmDiploTransport::MAX_MODEL_BYTES] = '\0';
	assert(LlmDiploEndpoint::isValid(endpoint));

	std::cout << "LLM diplomacy endpoint tests passed\n";
}
