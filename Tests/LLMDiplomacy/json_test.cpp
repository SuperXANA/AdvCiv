#include "CvLlmDiploJson.h"
#include <assert.h>
#include <string.h>
#include <string>

namespace
{
	std::string withText(const char* jsonString)
	{
		return std::string("{\"choices\":[{\"message\":{\"content\":") + jsonString + "}}]}";
	}

	int parse(std::string const& input, char* text, int capacity)
	{
		return LlmDiploJson::parseResponse(input.data(), static_cast<int>(input.size()), text, capacity);
	}

	void rejects(std::string const& input)
	{
		char text[64] = "old";
		assert(parse(input, text, sizeof(text)) == 0 && text[0] == '\0');
	}
}

int main()
{
	char body[1024];
	const char* model = "model/\"two\"";
	const char* prompt = "A \\\t\r\n\001 \xC3\xA9";
	int const written = LlmDiploJson::buildRequest(model, prompt, body, sizeof(body));
	assert(written > 0 && written == static_cast<int>(strlen(body)));
	assert(strstr(body, "\"model\":\"model/\\\"two\\\"\"") != NULL);
	assert(strstr(body, "\"role\":\"system\"") != NULL);
	assert(strstr(body, "Use any voice examples only for diction and tone") != NULL);
	assert(strstr(body, "\"role\":\"user\",\"content\":\"A \\\\\\u0009\\u000d\\u000a\\u0001 \xC3\xA9\"") != NULL);
	assert(strstr(body, "\"stream\":false,\"max_tokens\":128") != NULL);
	assert(LlmDiploJson::buildRequest(model, prompt, body, written + 1) == written);
	assert(LlmDiploJson::buildRequest(model, prompt, body, written) == 0 && body[0] == '\0');
	assert(LlmDiploJson::buildRequest(model, "\xED\xA0\x80", body, sizeof(body)) == 0);
	assert(LlmDiploJson::buildRequest("", prompt, body, sizeof(body)) == 0);
	assert(LlmDiploJson::buildRequest(model, NULL, body, sizeof(body)) == 0);
	assert(LlmDiploJson::buildRequest(model,
		"Authored line: Hello.\nVoice examples (style only):\n- Bonsoir, \"ma ch\xC3\xA9rie\"!", body, sizeof(body)) > 0);
	assert(strstr(body, "Authored line: Hello.\\u000aVoice examples (style only):\\u000a- Bonsoir, \\\"ma ch\xC3\xA9rie\\\"!") != NULL);

	char text[64];
	const char* const expected = "\"Peace\" \xC3\xA0 \xE2\x82\xAC \xF0\x9F\x91\x8B!";
	std::string const input = " \r\n{\"usage\":{\"value\":[-1.2E+2,true,false,null,{},[]]},"
		"\"cho\\u0069ces\":[{\"finish_reason\":\"stop\",\"message\":{\"role\":\"assistant\","
		"\"content\":\" \\t\\\"Peace\\\" \\u00E0 \xE2\x82\xAC \\uD83D\\uDC4B!\\n \"}},"
		"{\"message\":{\"content\":\"ignored\"}}]} \t";
	assert(parse(input, text, sizeof(text)) == static_cast<int>(strlen(expected)));
	assert(strcmp(text, expected) == 0);
	assert(parse(withText("\"\xC3\xA9\""), text, 3) == 2 && strcmp(text, "\xC3\xA9") == 0);
	assert(parse(withText("\"\xC3\xA9\""), text, 2) == 0 && text[0] == '\0');
	assert(parse(withText("\"a\\/b\\\\c\""), text, sizeof(text)) == 5 && strcmp(text, "a/b\\c") == 0);
	assert(parse("{\"choices\":[{\"message\":{\"content\":\"a\"}}],\"usage\":\"\\u0000\"}", text, sizeof(text)) == 1);

	rejects("{}");
	rejects("{\"choices\":[]}");
	rejects("{\"choices\":[{\"message\":{}},{\"message\":{\"content\":\"second\"}}]}");
	rejects("{\"choices\":[{\"message\":{\"content\":\"first\",\"content\":\"second\"}}]}");
	rejects("{\"choices\":[{\"message\":{\"content\":\"look valid\"}}],\"error\":{}}");
	rejects("{\"error\":{\"message\":\"bad key\"}}");
	rejects("{\"choices_\":[{\"message\":{\"content\":\"wrong key\"}}]}");
	rejects("{\"choices\":[{\"message\":{\"content\":\"nested\"}}],\"ignored\":002}");
	rejects("{\"choices\":[{\"message\":{\"content\":\"nested\"}}],\"ignored\":1e+}");
	rejects(withText("null"));
	rejects(withText("[]"));
	rejects(withText("\" \r\n\""));
	rejects(withText("\" \\r\\n\""));
	rejects(withText("\"A\\u0000B\""));
	rejects(withText("\"\\uD83D\""));
	rejects(withText("\"\\uD83D\\uFFFF\""));
	rejects(withText("\"\\uDC4B\""));
	rejects(withText("\"\\u1x00\""));
	rejects(withText("\"\xC0\x80\""));
	rejects(withText("\"\xE2\x22\xAA\""));
	rejects(withText("\"\xED\xA0\x80\""));
	rejects(withText("\"\xF4\x90\x80\x80\""));
	rejects(withText("\"text\"") + " trailing");
	rejects(withText("\"text\"") + std::string(1, '\0'));
	std::string const complete = withText("\"text\"");
	rejects(complete.substr(0, complete.size() - 1));
	rejects(std::string("{\"ignored\":") + std::string(30, '[') + "null"
		+ std::string(30, ']') + ",\"choices\":[{\"message\":{\"content\":\"text\"}}]}");
}
