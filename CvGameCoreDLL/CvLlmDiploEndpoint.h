#pragma once

#ifndef CV_LLM_DIPLO_ENDPOINT_H
#define CV_LLM_DIPLO_ENDPOINT_H

#include "CvLlmDiploTransport.h"

// The address policy is separate from Windows APIs so it can also be tested
// on platforms where the game DLL cannot be built.
namespace LlmDiploEndpoint
{
	inline bool isDigit(char c)
	{
		return c >= '0' && c <= '9';
	}

	inline bool isHostAlphaNumeric(char c)
	{
		return isDigit(c) || (c >= 'a' && c <= 'z') ||
				(c >= 'A' && c <= 'Z');
	}

	inline bool isValidHost(const char* szHost)
	{
		int iLabelLength = 0;
		for (int i = 0; i <= LlmDiploTransport::MAX_HOST_BYTES; ++i)
		{
			const char c = szHost[i];
			if (c == '\0' || c == '.')
			{
				if (iLabelLength == 0 || szHost[i - 1] == '-')
					return false;
				if (c == '\0')
					return true;
				// Accept a final dot for an absolute DNS name.
				if (i < LlmDiploTransport::MAX_HOST_BYTES &&
					szHost[i + 1] == '\0')
				{
					return true;
				}
				iLabelLength = 0;
				continue;
			}
			if ((!isHostAlphaNumeric(c) && (c != '-' || iLabelLength == 0)) ||
				++iLabelLength > 63)
			{
				return false;
			}
		}
		return false;
	}

	inline bool isValid(const LlmDiploTransport::Endpoint& kEndpoint)
	{
		if (kEndpoint.port < 1 || kEndpoint.port > 65535 ||
			!isValidHost(kEndpoint.host))
		{
			return false;
		}
		for (int i = 0; i <= LlmDiploTransport::MAX_MODEL_BYTES; ++i)
		{
			const unsigned char c = static_cast<unsigned char>(kEndpoint.model[i]);
			if (c == 0)
				return i > 0;
			if (c < 0x20 || c == 0x7F)
				return false;
		}
		return false;
	}

	// Parses only canonical dotted decimal. Any hostname or unusual numeric
	// spelling is separately resolved and the actual address checked.
	inline bool parseIpv4(const char* szHost, unsigned long& ulAddress)
	{
		unsigned long ulResult = 0;
		for (int i = 0; i < 4; ++i)
		{
			if (!isDigit(*szHost) || (*szHost == '0' && isDigit(szHost[1])))
				return false;
			unsigned long ulOctet = 0;
			do
			{
				ulOctet = ulOctet * 10 + static_cast<unsigned long>(*szHost - '0');
				if (ulOctet > 255)
					return false;
				++szHost;
			} while (isDigit(*szHost));
			ulResult = (ulResult << 8) | ulOctet;
			if (i < 3)
			{
				if (*szHost != '.')
					return false;
				++szHost;
			}
		}
		if (*szHost != '\0')
			return false;
		ulAddress = ulResult;
		return true;
	}

	// Address in host byte order. No other ranges (including link-local and
	// carrier-grade NAT) are private for this feature.
	inline bool isLocalOrPrivateIpv4(unsigned long ulAddress)
	{
		return (ulAddress >> 24) == 127 || (ulAddress >> 24) == 10 ||
				(ulAddress >> 16) == 0xC0A8UL || (ulAddress >> 20) == 0xAC1UL;
	}
}

#endif
