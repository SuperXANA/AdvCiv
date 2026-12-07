#include "CvGameCoreDLL.h"

#ifdef _MSC_VER
#pragma warning(push, 3)
#endif
#include <winsock2.h>
#include <wininet.h>
#include <stdio.h>
#include <string.h>
#ifdef _MSC_VER
#pragma warning(pop)
#pragma comment(lib, "wininet.lib")
#pragma comment(lib, "ws2_32.lib")
#endif

#include "CvLlmDiploTransport.h"
#include "CvLlmDiploEndpoint.h"
#include "CvLlmDiploJson.h"

namespace
{
	enum
	{
		MAX_WIRE_BYTES = 32768,
		MAX_BEARER_BYTES = 4096,
		IPV4_NAME_BYTES = 16
	};
	const DWORD CONNECT_TIMEOUT = 5000;
	const DWORD SEND_TIMEOUT = 5000;
	const DWORD RECEIVE_TIMEOUT = 15000;
	const DWORD REQUEST_TIMEOUT = 30000;

	class InternetHandle
	{
	public:
		explicit InternetHandle(HINTERNET hInternet) : m_hInternet(hInternet) {}
		~InternetHandle()
		{
			if (m_hInternet != NULL)
				InternetCloseHandle(m_hInternet);
		}
		HINTERNET get() const { return m_hInternet; }

	private:
		InternetHandle(const InternetHandle&);
		InternetHandle& operator=(const InternetHandle&);
		HINTERNET m_hInternet;
	};

	class WinsockSession
	{
	public:
		WinsockSession()
		{
			WSADATA kData;
			m_bReady = WSAStartup(MAKEWORD(2, 0), &kData) == 0;
		}
		~WinsockSession()
		{
			if (m_bReady)
				WSACleanup();
		}
		bool isReady() const { return m_bReady; }

	private:
		WinsockSession(const WinsockSession&);
		WinsockSession& operator=(const WinsockSession&);
		bool m_bReady;
	};

	bool pinPrivateAddress(unsigned long ulAddress, char* szNumericHost)
	{
		if (!LlmDiploEndpoint::isLocalOrPrivateIpv4(ulAddress))
			return false;
		// The longest possible string is 255.255.255.255 and its terminator.
		sprintf(szNumericHost, "%lu.%lu.%lu.%lu", (ulAddress >> 24) & 255UL,
				(ulAddress >> 16) & 255UL, (ulAddress >> 8) & 255UL, ulAddress & 255UL);
		return true;
	}

	bool resolvePrivateHost(const char* szHost, char* szNumericHost)
	{
		if (lstrcmpiA(szHost, "localhost") == 0 ||
			lstrcmpiA(szHost, "localhost.") == 0)
		{
			return pinPrivateAddress(0x7F000001UL, szNumericHost);
		}
		unsigned long ulAddress = 0;
		if (LlmDiploEndpoint::parseIpv4(szHost, ulAddress))
			return pinPrivateAddress(ulAddress, szNumericHost);

		// The DLL targets a Windows 2000 SDK level. gethostbyname supports
		// DNS and hosts-file names without a dependency on newer address APIs.
		WinsockSession kWinsock;
		if (!kWinsock.isReady())
			return false;
		const hostent* pHost = gethostbyname(szHost);
		if (pHost == NULL || pHost->h_addrtype != AF_INET ||
			pHost->h_length != static_cast<short>(sizeof(ulAddress)) ||
			pHost->h_addr_list == NULL)
		{
			return false;
		}
		for (int i = 0; pHost->h_addr_list[i] != NULL; ++i)
		{
			memcpy(&ulAddress, pHost->h_addr_list[i], sizeof(ulAddress));
			if (pinPrivateAddress(ntohl(ulAddress), szNumericHost))
				return true;
		}
		return false;
	}

	DWORD remainingTime(DWORD dwStart)
	{
		// Unsigned subtraction handles GetTickCount wrapping during a request.
		DWORD dwElapsed = GetTickCount() - dwStart;
		return dwElapsed < REQUEST_TIMEOUT ? REQUEST_TIMEOUT - dwElapsed : 0;
	}

	DWORD capTimeout(DWORD dwBudget, DWORD dwMax)
	{
		return dwBudget < dwMax ? dwBudget : dwMax;
	}

	bool setOption(HINTERNET hInternet, DWORD dwOption, DWORD dwValue)
	{
		return InternetSetOptionA(hInternet, dwOption, &dwValue,
				sizeof(dwValue)) != FALSE;
	}

	bool addHostHeader(HINTERNET hRequest, const char* szHost, int iPort)
	{
		// The validated hostname cannot inject another header. Keep the
		// original authority for LAN virtual hosts while connecting by IP.
		char acHeader[LlmDiploTransport::MAX_HOST_BYTES + 17];
		const int iLength = sprintf(acHeader, "Host: %s:%d\r\n", szHost, iPort);
		return iLength > 0 && HttpAddRequestHeadersA(hRequest, acHeader,
				static_cast<DWORD>(iLength),
				HTTP_ADDREQ_FLAG_ADD | HTTP_ADDREQ_FLAG_REPLACE) != FALSE;
	}

	bool addBearerHeader(HINTERNET hRequest)
	{
		static const char szPrefix[] = "Authorization: Bearer ";
		enum { PREFIX_BYTES = sizeof(szPrefix) - 1 };
		char acHeader[PREFIX_BYTES + MAX_BEARER_BYTES + 2];
		const DWORD dwLength = GetEnvironmentVariableA("ADVC_LLM_DIPLOMACY_API_KEY",
				acHeader + PREFIX_BYTES, MAX_BEARER_BYTES + 1);
		if (dwLength == 0)
			return true; // Unauthenticated HTTPS endpoint.
		bool bValid = dwLength <= MAX_BEARER_BYTES;
		for (DWORD i = 0; bValid && i < dwLength; ++i)
		{
			const unsigned char c = static_cast<unsigned char>(acHeader[PREFIX_BYTES + i]);
			bValid = c > 0x20 && c < 0x7F;
		}
		bool bAdded = false;
		if (bValid)
		{
			memcpy(acHeader, szPrefix, PREFIX_BYTES);
			acHeader[PREFIX_BYTES + dwLength] = '\r';
			acHeader[PREFIX_BYTES + dwLength + 1] = '\n';
			bAdded = HttpAddRequestHeadersA(hRequest, acHeader,
					PREFIX_BYTES + dwLength + 2, HTTP_ADDREQ_FLAG_ADD) != FALSE;
		}
		SecureZeroMemory(acHeader, sizeof(acHeader));
		return bAdded;
	}
}

bool LlmDiploTransport::isValidEndpoint(const Endpoint& kEndpoint)
{
	return LlmDiploEndpoint::isValid(kEndpoint);
}

int LlmDiploTransport::request(const Endpoint& kEndpoint, const char* szPromptUtf8,
		char* szTextUtf8)
{
	if (szTextUtf8 == NULL)
		return 0;
	szTextUtf8[0] = '\0';
	if (szPromptUtf8 == NULL || !isValidEndpoint(kEndpoint))
		return 0;

	int iPromptBytes = 0;
	while (iPromptBytes <= MAX_PROMPT_BYTES && szPromptUtf8[iPromptBytes] != '\0')
		++iPromptBytes;
	if (iPromptBytes == 0 || iPromptBytes > MAX_PROMPT_BYTES)
		return 0;

	const DWORD dwStart = GetTickCount();
	char acNumericHost[IPV4_NAME_BYTES];
	const bool bPaidHttps = kEndpoint.allowPaid && kEndpoint.useHttps;
	const char* szConnectHost = kEndpoint.host;
	if (!bPaidHttps)
	{
		// Never give WinINet a name to resolve in local-only mode, even
		// if the first DNS lookup returned only local/private addresses.
		// TLS, if configured, still needs a valid cert for that address.
		if (!resolvePrivateHost(kEndpoint.host, acNumericHost))
			return 0;
		szConnectHost = acNumericHost;
	}

	// Reuse this bounded wire buffer for the request and response.
	char acBody[MAX_WIRE_BYTES + 1];
	const int iBodyBytes = LlmDiploJson::buildRequest(kEndpoint.model, szPromptUtf8,
			acBody, sizeof(acBody));
	const DWORD dwBudget = remainingTime(dwStart);
	if (iBodyBytes <= 0 || dwBudget == 0)
		return 0;

	// System proxy settings and automatic redirects must not be able to
	// send a prompt anywhere other than the approved destination.
	const InternetHandle kSession(InternetOpenA("AdvCiv-Diplomacy/1",
			INTERNET_OPEN_TYPE_DIRECT, NULL, NULL, 0));
	if (kSession.get() == NULL ||
		!setOption(kSession.get(), INTERNET_OPTION_CONNECT_TIMEOUT,
			capTimeout(dwBudget, CONNECT_TIMEOUT)) ||
		!setOption(kSession.get(), INTERNET_OPTION_SEND_TIMEOUT,
			capTimeout(dwBudget, SEND_TIMEOUT)) ||
		!setOption(kSession.get(), INTERNET_OPTION_RECEIVE_TIMEOUT,
			capTimeout(dwBudget, RECEIVE_TIMEOUT)) ||
		!setOption(kSession.get(), INTERNET_OPTION_CONNECT_RETRIES, 1))
	{
		return 0;
	}
	const InternetHandle kConnection(InternetConnectA(kSession.get(), szConnectHost,
			static_cast<INTERNET_PORT>(kEndpoint.port), NULL, NULL,
			INTERNET_SERVICE_HTTP, 0, 0));
	if (kConnection.get() == NULL)
		return 0;

	DWORD dwFlags = INTERNET_FLAG_NO_AUTO_REDIRECT | INTERNET_FLAG_NO_AUTH |
			INTERNET_FLAG_NO_COOKIES | INTERNET_FLAG_NO_UI |
			INTERNET_FLAG_NO_CACHE_WRITE | INTERNET_FLAG_RELOAD;
	if (kEndpoint.useHttps)
		dwFlags |= INTERNET_FLAG_SECURE;
	const char* aszAccept[] = { "application/json", NULL };
	const InternetHandle kRequest(HttpOpenRequestA(kConnection.get(), "POST",
			"/v1/chat/completions", NULL, NULL, aszAccept, dwFlags, 0));
	if (kRequest.get() == NULL || remainingTime(dwStart) == 0 ||
		(!bPaidHttps && strcmp(kEndpoint.host, acNumericHost) != 0 &&
			!addHostHeader(kRequest.get(), kEndpoint.host, kEndpoint.port)) ||
		(bPaidHttps && !addBearerHeader(kRequest.get())))
	{
		return 0;
	}

	static const char szHeaders[] =
			"Content-Type: application/json; charset=UTF-8\r\n"
			"Accept-Encoding: identity\r\n";
	if (!HttpSendRequestA(kRequest.get(), szHeaders, sizeof(szHeaders) - 1, acBody,
			static_cast<DWORD>(iBodyBytes)))
	{
		return 0;
	}
	DWORD dwStatus = 0;
	DWORD dwStatusBytes = sizeof(dwStatus);
	if (!HttpQueryInfoA(kRequest.get(), HTTP_QUERY_STATUS_CODE | HTTP_QUERY_FLAG_NUMBER,
			&dwStatus, &dwStatusBytes, NULL) || dwStatus < 200 || dwStatus >= 300)
	{
		return 0;
	}

	DWORD dwTotal = 0;
	DWORD dwReadTimeout = 0;
	for (;;)
	{
		const DWORD dwRemaining = remainingTime(dwStart);
		if (dwRemaining == 0)
			return 0;
		const DWORD dwTimeout = capTimeout(dwRemaining, RECEIVE_TIMEOUT);
		if (dwTimeout != dwReadTimeout)
		{
			if (!setOption(kRequest.get(), INTERNET_OPTION_RECEIVE_TIMEOUT, dwTimeout))
				return 0;
			dwReadTimeout = dwTimeout;
		}
		DWORD dwRead = 0;
		// At the limit, read one more byte to distinguish EOF from overflow.
		const DWORD dwCapacity = capTimeout((MAX_WIRE_BYTES + 1) - dwTotal, 4096);
		if (!InternetReadFile(kRequest.get(), acBody + dwTotal, dwCapacity, &dwRead) ||
			remainingTime(dwStart) == 0)
		{
			return 0;
		}
		if (dwRead == 0)
			break;
		dwTotal += dwRead;
		if (dwTotal > MAX_WIRE_BYTES)
			return 0;
	}
	return LlmDiploJson::parseResponse(acBody, static_cast<int>(dwTotal),
			szTextUtf8, MAX_TEXT_BYTES + 1);
}
